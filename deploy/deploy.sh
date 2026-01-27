#!/bin/bash
# Deployment script for Solana DeFi Price Prediction Agent
# Run from the project root directory
#
# Usage: ./deploy/deploy.sh [command]
# Commands:
#   start       - Build and start containers
#   stop        - Stop containers
#   restart     - Restart containers
#   update      - Pull latest code and rebuild
#   logs        - Show container logs
#   status      - Show container status
#   clean       - Remove containers and images

set -e

# Configuration
PROJECT_DIR="${PROJECT_DIR:-$(pwd)}"
COMPOSE_FILE="${PROJECT_DIR}/docker-compose.yml"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check prerequisites
check_prerequisites() {
    if ! command -v docker &> /dev/null; then
        log_error "Docker is not installed. Run deploy/ec2-setup.sh first."
        exit 1
    fi

    if ! docker info &> /dev/null; then
        log_error "Docker daemon is not running or you don't have permission."
        log_info "Try: sudo systemctl start docker"
        log_info "Or add yourself to docker group: sudo usermod -aG docker \$USER"
        exit 1
    fi

    if [ ! -f "${PROJECT_DIR}/.env" ]; then
        log_warn ".env file not found. Creating from .env.example..."
        if [ -f "${PROJECT_DIR}/.env.example" ]; then
            cp "${PROJECT_DIR}/.env.example" "${PROJECT_DIR}/.env"
            log_warn "Please edit .env file with your API keys before starting."
            exit 1
        else
            log_error ".env.example not found. Create .env file manually."
            exit 1
        fi
    fi
}

# Start containers
cmd_start() {
    log_info "Building and starting containers..."
    docker compose -f "$COMPOSE_FILE" up -d --build

    log_info "Waiting for health check..."
    sleep 10

    if docker compose -f "$COMPOSE_FILE" ps | grep -q "healthy"; then
        log_info "Application started successfully!"
        log_info "API available at: http://localhost:8000"
        log_info "API docs at: http://localhost:8000/docs"
    else
        log_warn "Application started but health check pending..."
        log_info "Check logs with: ./deploy/deploy.sh logs"
    fi
}

# Stop containers
cmd_stop() {
    log_info "Stopping containers..."
    docker compose -f "$COMPOSE_FILE" down
    log_info "Containers stopped."
}

# Restart containers
cmd_restart() {
    log_info "Restarting containers..."
    docker compose -f "$COMPOSE_FILE" restart
    log_info "Containers restarted."
}

# Update and rebuild
cmd_update() {
    log_info "Pulling latest code..."
    git pull origin main

    log_info "Rebuilding containers..."
    docker compose -f "$COMPOSE_FILE" up -d --build

    log_info "Update complete!"
}

# Show logs
cmd_logs() {
    docker compose -f "$COMPOSE_FILE" logs -f
}

# Show status
cmd_status() {
    echo ""
    log_info "Container Status:"
    docker compose -f "$COMPOSE_FILE" ps
    echo ""

    log_info "Resource Usage:"
    docker stats --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}" \
        $(docker compose -f "$COMPOSE_FILE" ps -q) 2>/dev/null || true
    echo ""

    log_info "Recent Logs:"
    docker compose -f "$COMPOSE_FILE" logs --tail=10
}

# Clean up
cmd_clean() {
    log_warn "This will remove all containers and images for this project."
    read -p "Are you sure? (y/N) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        log_info "Stopping and removing containers..."
        docker compose -f "$COMPOSE_FILE" down --rmi all --volumes --remove-orphans

        log_info "Cleanup complete."
    else
        log_info "Cleanup cancelled."
    fi
}

# Production mode with nginx
cmd_production() {
    log_info "Starting in production mode with nginx..."
    docker compose -f "$COMPOSE_FILE" --profile production up -d --build
    log_info "Production deployment complete!"
    log_info "Application available at: http://localhost (port 80)"
}

# Show help
cmd_help() {
    echo "Solana DeFi Price Prediction Agent - Deployment Script"
    echo ""
    echo "Usage: ./deploy/deploy.sh [command]"
    echo ""
    echo "Commands:"
    echo "  start       Build and start containers"
    echo "  stop        Stop containers"
    echo "  restart     Restart containers"
    echo "  update      Pull latest code and rebuild"
    echo "  logs        Show container logs (follow mode)"
    echo "  status      Show container status and resource usage"
    echo "  clean       Remove containers, images, and volumes"
    echo "  production  Start with nginx reverse proxy"
    echo "  help        Show this help message"
    echo ""
    echo "Examples:"
    echo "  ./deploy/deploy.sh start"
    echo "  ./deploy/deploy.sh logs"
    echo "  ./deploy/deploy.sh update"
}

# Main
cd "$PROJECT_DIR"

case "${1:-help}" in
    start)
        check_prerequisites
        cmd_start
        ;;
    stop)
        cmd_stop
        ;;
    restart)
        check_prerequisites
        cmd_restart
        ;;
    update)
        check_prerequisites
        cmd_update
        ;;
    logs)
        cmd_logs
        ;;
    status)
        cmd_status
        ;;
    clean)
        cmd_clean
        ;;
    production)
        check_prerequisites
        cmd_production
        ;;
    help|--help|-h)
        cmd_help
        ;;
    *)
        log_error "Unknown command: $1"
        cmd_help
        exit 1
        ;;
esac
