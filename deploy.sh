#!/bin/bash

# ===============================================
# Launches UI - Deploy with Auto-Rollback
# ===============================================
# Pulls latest code, rebuilds services, checks health,
# and rolls back automatically if something breaks.
#
# Usage: bash deploy.sh
# ===============================================

set -euo pipefail

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

# Services to rebuild (NOT lightrag, qdrant, postgres, nginx, certbot)
SERVICES="launches-ui telegram-worker"

# Timeouts
HEALTH_TIMEOUT=90
HEALTH_INTERVAL=5

# ===============================================
# Helper functions
# ===============================================

log_info()  { echo -e "${CYAN}[INFO]${NC} $1"; }
log_ok()    { echo -e "${GREEN}[OK]${NC} $1"; }
log_warn()  { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }
log_step()  { echo -e "\n${BOLD}=== $1 ===${NC}"; }

timestamp() { date '+%Y-%m-%d %H:%M:%S'; }

# ===============================================
# Pre-flight checks
# ===============================================

log_step "Pre-flight checks"

if ! docker info > /dev/null 2>&1; then
    log_error "Docker daemon is not running"
    exit 1
fi
log_ok "Docker is running"

if ! git rev-parse --is-inside-work-tree > /dev/null 2>&1; then
    log_error "Not inside a git repository"
    exit 1
fi
log_ok "Git repository detected"

BRANCH=$(git rev-parse --abbrev-ref HEAD)
log_info "Current branch: ${BOLD}$BRANCH${NC}"

# Check for uncommitted changes
if ! git diff-index --quiet HEAD -- 2>/dev/null; then
    log_warn "Uncommitted changes detected. Stashing..."
    git stash
    STASHED=true
else
    STASHED=false
fi

# ===============================================
# 1. Save current commit for rollback
# ===============================================

log_step "1. Saving current state"

PREV_COMMIT=$(git rev-parse HEAD)
PREV_SHORT=$(git rev-parse --short HEAD)
log_info "Current commit: ${BOLD}$PREV_SHORT${NC} ($(git log -1 --format='%s' HEAD))"

# ===============================================
# 2. Git pull
# ===============================================

log_step "2. Pulling latest changes"

if ! git pull origin "$BRANCH"; then
    log_error "git pull failed"
    if [ "$STASHED" = true ]; then
        git stash pop 2>/dev/null || true
    fi
    exit 1
fi

NEW_COMMIT=$(git rev-parse HEAD)
NEW_SHORT=$(git rev-parse --short HEAD)

if [ "$PREV_COMMIT" = "$NEW_COMMIT" ]; then
    log_info "Already up to date ($NEW_SHORT). Nothing to deploy."
    if [ "$STASHED" = true ]; then
        git stash pop 2>/dev/null || true
    fi
    exit 0
else
    log_ok "Updated: $PREV_SHORT -> $NEW_SHORT"
    log_info "$(git log --oneline "$PREV_COMMIT".."$NEW_COMMIT" | head -10)"
fi

# ===============================================
# 3. Build and restart services
# ===============================================

log_step "3. Building services"

if ! docker compose build $SERVICES; then
    log_error "Build failed, rolling back..."
    git reset --hard "$PREV_COMMIT"
    docker compose build $SERVICES
    docker compose up -d $SERVICES
    docker exec nginx nginx -s reload 2>/dev/null || true
    log_error "Rolled back to $PREV_SHORT after build failure"
    if [ "$STASHED" = true ]; then
        git stash pop 2>/dev/null || true
    fi
    exit 1
fi
log_ok "Build completed"

log_step "4. Restarting services"

docker compose up -d $SERVICES
log_ok "Services restarted"

# ===============================================
# 5. Wait for containers to become healthy
# ===============================================

log_step "5. Waiting for health checks"

wait_for_healthy() {
    local container=$1
    local elapsed=0

    while [ $elapsed -lt $HEALTH_TIMEOUT ]; do
        local status
        status=$(docker inspect --format='{{.State.Health.Status}}' "$container" 2>/dev/null || echo "not_found")

        case "$status" in
            healthy)
                log_ok "$container is healthy (${elapsed}s)"
                return 0
                ;;
            unhealthy)
                log_error "$container is unhealthy"
                docker logs --tail 20 "$container" 2>&1 | head -15
                return 1
                ;;
            not_found)
                log_error "$container not found"
                return 1
                ;;
            *)
                # starting or no status yet
                printf "\r  Waiting for %s... %ds/%ds (%s)  " "$container" "$elapsed" "$HEALTH_TIMEOUT" "$status"
                ;;
        esac

        sleep $HEALTH_INTERVAL
        elapsed=$((elapsed + HEALTH_INTERVAL))
    done

    echo ""
    log_error "$container health check timed out after ${HEALTH_TIMEOUT}s"
    docker logs --tail 20 "$container" 2>&1 | head -15
    return 1
}

HEALTH_OK=true

for container in telegram-worker launches-ui; do
    if ! wait_for_healthy "$container"; then
        HEALTH_OK=false
        break
    fi
done

# ===============================================
# 6. Verify health endpoints via docker exec
# ===============================================

if [ "$HEALTH_OK" = true ]; then
    log_step "6. Verifying health endpoints"

    # launches-ui health
    if docker exec launches-ui curl -sf http://localhost:8000/health > /dev/null 2>&1; then
        log_ok "launches-ui /health responds OK"
    else
        log_error "launches-ui /health failed"
        HEALTH_OK=false
    fi

    # telegram-worker health
    if docker exec telegram-worker curl -sf http://localhost:8001/worker/health > /dev/null 2>&1; then
        log_ok "telegram-worker /worker/health responds OK"
    else
        log_error "telegram-worker /worker/health failed"
        HEALTH_OK=false
    fi
fi

# ===============================================
# 7. Result: success or rollback
# ===============================================

if [ "$HEALTH_OK" = true ]; then
    log_step "7. Finalizing deploy"

    # Reload nginx to pick up new container IPs (DNS cache gotcha)
    if docker exec nginx nginx -s reload 2>/dev/null; then
        log_ok "Nginx reloaded"
    else
        log_warn "Nginx reload failed (may not be running)"
    fi

    echo ""
    echo -e "${GREEN}${BOLD}Deploy successful!${NC}"
    echo -e "  Commit: ${BOLD}$NEW_SHORT${NC} ($(git log -1 --format='%s' HEAD))"
    echo -e "  Time:   $(timestamp)"

    if [ "$STASHED" = true ]; then
        git stash pop 2>/dev/null || true
    fi

    exit 0
else
    log_step "7. Rolling back"

    log_warn "Deploy failed, rolling back to $PREV_SHORT..."

    git reset --hard "$PREV_COMMIT"

    log_info "Rebuilding with previous version..."
    docker compose build $SERVICES
    docker compose up -d $SERVICES

    # Wait briefly for rollback containers
    sleep 10

    # Reload nginx after rollback
    docker exec nginx nginx -s reload 2>/dev/null || true

    # Verify rollback health
    ROLLBACK_OK=true
    for container in launches-ui telegram-worker; do
        local_status=$(docker inspect --format='{{.State.Health.Status}}' "$container" 2>/dev/null || echo "unknown")
        if [ "$local_status" = "healthy" ]; then
            log_ok "$container healthy after rollback"
        else
            log_warn "$container status: $local_status (may still be starting)"
            ROLLBACK_OK=false
        fi
    done

    echo ""
    if [ "$ROLLBACK_OK" = true ]; then
        echo -e "${YELLOW}${BOLD}Deploy failed - rolled back to $PREV_SHORT${NC}"
    else
        echo -e "${RED}${BOLD}Deploy failed - rollback may be incomplete. Check manually!${NC}"
        echo "  Run: docker compose ps"
        echo "  Run: docker compose logs -f $SERVICES"
    fi

    echo -e "  Failed commit: ${BOLD}$NEW_SHORT${NC}"
    echo -e "  Reverted to:   ${BOLD}$PREV_SHORT${NC}"
    echo -e "  Time:          $(timestamp)"

    if [ "$STASHED" = true ]; then
        git stash pop 2>/dev/null || true
    fi

    exit 1
fi
