"""
Pulumi Infrastructure: FastAPI on ECS Fargate + ALB
Stack: ECR → Docker Build/Push → ECS Cluster → Fargate Service → ALB
"""

import pulumi
import pulumi_aws as aws
import pulumi_docker as docker

# ── Config ────────────────────────────────────────────────────────────────────
config      = pulumi.Config()
app_name    = config.get("appName")    or "fastapi-ecs-demo"
app_env     = config.get("appEnv")     or "production"
aws_region  = config.get("awsRegion")  or "us-east-2"
cpu         = config.get_int("cpu")    or 256   # vCPU units  (256 = 0.25 vCPU)
memory      = config.get_int("memory") or 512   # MB
desired     = config.get_int("desiredCount") or 2

# ── VPC (default VPC for simplicity; swap for custom in prod) ─────────────────
default_vpc = aws.ec2.get_vpc(default=True)
default_subnets = aws.ec2.get_subnets(filters=[
    {"name": "vpc-id",           "values": [default_vpc.id]},
    {"name": "default-for-az",   "values": ["true"]},
])

# ── ECR Repository ────────────────────────────────────────────────────────────
ecr_repo = aws.ecr.Repository(
    f"{app_name}-repo",
    name                 = app_name,
    image_tag_mutability = "MUTABLE",
    force_delete         = True,  # handy for teardown during dev
    image_scanning_configuration=aws.ecr.RepositoryImageScanningConfigurationArgs(
        scan_on_push=True,
    ),
    tags={"Environment": app_env, "ManagedBy": "Pulumi"},
)

# ECR lifecycle policy – keep only the last 10 images
aws.ecr.LifecyclePolicy(
    f"{app_name}-lifecycle",
    repository=ecr_repo.name,
    policy="""{
        "rules": [{
            "rulePriority": 1,
            "description": "Keep last 10 images",
            "selection": {
                "tagStatus":   "any",
                "countType":   "imageCountMoreThan",
                "countNumber": 10
            },
            "action": { "type": "expire" }
        }]
    }""",
)

# ── Docker image build & push to ECR ─────────────────────────────────────────
auth_token = aws.ecr.get_authorization_token_output(registry_id=ecr_repo.registry_id)

image = docker.Image(
    f"{app_name}-image",
    build=docker.DockerBuildArgs(
        context    = "../app",   # path to the Dockerfile directory
        platform   = "linux/amd64",
    ),
    image_name=ecr_repo.repository_url.apply(lambda url: f"{url}:latest"),
    registry=docker.RegistryArgs(
        server   = ecr_repo.repository_url,
        username = auth_token.user_name,
        password = auth_token.password,
    ),
)

# ── IAM: ECS Task Execution Role ──────────────────────────────────────────────
execution_role = aws.iam.Role(
    f"{app_name}-exec-role",
    assume_role_policy="""{
        "Version": "2012-10-17",
        "Statement": [{
            "Effect":    "Allow",
            "Principal": { "Service": "ecs-tasks.amazonaws.com" },
            "Action":    "sts:AssumeRole"
        }]
    }""",
    tags={"ManagedBy": "Pulumi"},
)

aws.iam.RolePolicyAttachment(
    f"{app_name}-exec-policy",
    role       = execution_role.name,
    policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy",
)

# Task Role (for app-level AWS calls, e.g. S3, Secrets Manager)
task_role = aws.iam.Role(
    f"{app_name}-task-role",
    assume_role_policy="""{
        "Version": "2012-10-17",
        "Statement": [{
            "Effect":    "Allow",
            "Principal": { "Service": "ecs-tasks.amazonaws.com" },
            "Action":    "sts:AssumeRole"
        }]
    }""",
    tags={"ManagedBy": "Pulumi"},
)

# ── Security Groups ───────────────────────────────────────────────────────────
alb_sg = aws.ec2.SecurityGroup(
    f"{app_name}-alb-sg",
    vpc_id      = default_vpc.id,
    description = "Allow HTTP from the internet",
    ingress=[aws.ec2.SecurityGroupIngressArgs(
        protocol    = "tcp",
        from_port   = 80,
        to_port     = 80,
        cidr_blocks = ["0.0.0.0/0"],
    )],
    egress=[aws.ec2.SecurityGroupEgressArgs(
        protocol    = "-1",
        from_port   = 0,
        to_port     = 0,
        cidr_blocks = ["0.0.0.0/0"],
    )],
    tags={"ManagedBy": "Pulumi"},
)

ecs_sg = aws.ec2.SecurityGroup(
    f"{app_name}-ecs-sg",
    vpc_id      = default_vpc.id,
    description = "Allow traffic from ALB only",
    ingress=[aws.ec2.SecurityGroupIngressArgs(
        protocol                 = "tcp",
        from_port                = 8000,
        to_port                  = 8000,
        security_groups          = [alb_sg.id],  # only from ALB
    )],
    egress=[aws.ec2.SecurityGroupEgressArgs(
        protocol    = "-1",
        from_port   = 0,
        to_port     = 0,
        cidr_blocks = ["0.0.0.0/0"],
    )],
    tags={"ManagedBy": "Pulumi"},
)

# ── Application Load Balancer ─────────────────────────────────────────────────
alb = aws.lb.LoadBalancer(
    f"{app_name}-alb",
    internal           = False,
    load_balancer_type = "application",
    security_groups    = [alb_sg.id],
    subnets            = default_subnets.ids,
    tags={"Environment": app_env, "ManagedBy": "Pulumi"},
)

target_group = aws.lb.TargetGroup(
    f"{app_name}-tg",
    port        = 8000,
    protocol    = "HTTP",
    target_type = "ip",           # required for Fargate
    vpc_id      = default_vpc.id,
    health_check=aws.lb.TargetGroupHealthCheckArgs(
        path                = "/health",
        interval            = 30,
        timeout             = 5,
        healthy_threshold   = 2,
        unhealthy_threshold = 3,
        matcher             = "200",
    ),
    tags={"ManagedBy": "Pulumi"},
)

listener = aws.lb.Listener(
    f"{app_name}-listener",
    load_balancer_arn = alb.arn,
    port              = 80,
    protocol          = "HTTP",
    default_actions   = [aws.lb.ListenerDefaultActionArgs(
        type             = "forward",
        target_group_arn = target_group.arn,
    )],
)

# ── CloudWatch Log Group ──────────────────────────────────────────────────────
log_group = aws.cloudwatch.LogGroup(
    f"/ecs/{app_name}",
    retention_in_days = 14,
    tags={"ManagedBy": "Pulumi"},
)

# ── ECS Cluster ───────────────────────────────────────────────────────────────
cluster = aws.ecs.Cluster(
    f"{app_name}-cluster",
    name = f"{app_name}-cluster",
    settings=[aws.ecs.ClusterSettingArgs(
        name  = "containerInsights",
        value = "enabled",
    )],
    tags={"Environment": app_env, "ManagedBy": "Pulumi"},
)

# ── ECS Task Definition ───────────────────────────────────────────────────────
task_definition = pulumi.Output.all(
    image.image_name,
    log_group.name,
    execution_role.arn,
    task_role.arn,
).apply(lambda args: aws.ecs.TaskDefinition(
    f"{app_name}-task",
    family                   = app_name,
    cpu                      = str(cpu),
    memory                   = str(memory),
    network_mode             = "awsvpc",
    requires_compatibilities = ["FARGATE"],
    execution_role_arn       = args[2],
    task_role_arn            = args[3],
    container_definitions    = pulumi.Output.json_dumps([{
        "name":      app_name,
        "image":     args[0],
        "essential": True,
        "portMappings": [{"containerPort": 8000, "protocol": "tcp"}],
        "environment": [
            {"name": "APP_ENV",            "value": app_env},
            {"name": "AWS_DEFAULT_REGION", "value": aws_region},
        ],
        "logConfiguration": {
            "logDriver": "awslogs",
            "options": {
                "awslogs-group":         args[1],
                "awslogs-region":        aws_region,
                "awslogs-stream-prefix": "ecs",
            },
        },
        "healthCheck": {
            "command":     ["CMD-SHELL", "curl -f http://localhost:8000/health || exit 1"],
            "interval":    30,
            "timeout":     5,
            "retries":     3,
            "startPeriod": 10,
        },
    }]),
))

# ── ECS Fargate Service ───────────────────────────────────────────────────────
service = task_definition.apply(lambda td: aws.ecs.Service(
    f"{app_name}-service",
    cluster         = cluster.arn,
    task_definition = td.arn,
    launch_type     = "FARGATE",
    desired_count   = desired,
    network_configuration=aws.ecs.ServiceNetworkConfigurationArgs(
        subnets          = default_subnets.ids,
        security_groups  = [ecs_sg.id],
        assign_public_ip = True,  # needed in default VPC; use False with NAT Gateway
    ),
    load_balancers=[aws.ecs.ServiceLoadBalancerArgs(
        target_group_arn = target_group.arn,
        container_name   = app_name,
        container_port   = 8000,
    )],
    # Zero-downtime rolling deploy
    deployment_minimum_healthy_percent = 100,
    deployment_maximum_percent         = 200,
    opts=pulumi.ResourceOptions(depends_on=[listener]),
))

# ── Outputs ───────────────────────────────────────────────────────────────────
pulumi.export("ecr_repository_url",  ecr_repo.repository_url)
pulumi.export("docker_image",        image.image_name)
pulumi.export("ecs_cluster_name",    cluster.name)
pulumi.export("alb_dns_name",        alb.dns_name)
pulumi.export("app_url",             alb.dns_name.apply(lambda d: f"http://{d}"))
pulumi.export("cloudwatch_log_group", log_group.name)