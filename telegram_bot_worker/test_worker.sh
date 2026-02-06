#!/bin/bash
# Test script for Telegram Worker

WORKER_URL="${WORKER_URL:-http://localhost:8001}"

echo "Testing Telegram Worker at $WORKER_URL"
echo "=========================================="

# Test 1: Health check
echo -e "\n1. Health check:"
curl -s "$WORKER_URL/health" | python3 -m json.tool

# Test 2: List bots
echo -e "\n2. List bots:"
curl -s "$WORKER_URL/worker/bots" | python3 -m json.tool

# Test 3: Root endpoint
echo -e "\n3. Root endpoint:"
curl -s "$WORKER_URL/" | python3 -m json.tool

echo -e "\n=========================================="
echo "Worker tests completed"
