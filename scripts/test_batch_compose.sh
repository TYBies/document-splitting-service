#!/bin/bash
set -e

echo "========================================="
echo "BATCH PROCESSOR TEST (Docker Compose)"
echo "========================================="
echo ""

# Configuration
INPUT_DIR="${LOCAL_INPUT_DIR:-./input}"
BATCH1="test_batch_001"
BATCH2="test_batch_002"

# Create test batches
echo "Creating test batches in $INPUT_DIR..."
mkdir -p "$INPUT_DIR/$BATCH1" "$INPUT_DIR/$BATCH2"

# Copy sample TIFF files (if available)
if [ -d "examples/data/BK0005" ]; then
    echo "Copying sample TIFF files to test batches..."
    cp examples/data/BK0005/0005_0001.tif "$INPUT_DIR/$BATCH1/" 2>/dev/null || echo "  Note: Sample files not found, using empty batches"
    cp examples/data/BK0005/0005_0035_TOP.tif "$INPUT_DIR/$BATCH1/" 2>/dev/null || true
    cp examples/data/BK0005/0005_0001.tif "$INPUT_DIR/$BATCH2/" 2>/dev/null || true
    cp examples/data/BK0005/0005_0076_TOP.tif "$INPUT_DIR/$BATCH2/" 2>/dev/null || true
else
    echo "  Note: No sample files found in examples/data/BK0005"
fi

# Create .lock files to trigger processing
echo "Creating .lock files..."
touch "$INPUT_DIR/$BATCH1/.lock"
touch "$INPUT_DIR/$BATCH2/.lock"

echo ""
echo "Test batches created:"
echo "  - $INPUT_DIR/$BATCH1/"
ls -la "$INPUT_DIR/$BATCH1/"
echo ""
echo "  - $INPUT_DIR/$BATCH2/"
ls -la "$INPUT_DIR/$BATCH2/"
echo ""

# Start batch processor with profile
echo "Starting batch processor with docker-compose..."
echo "Command: docker-compose --profile batch up -d batch-processor"
echo ""
docker-compose --profile batch up -d batch-processor

echo ""
echo "Batch processor started. Monitoring logs for 60 seconds..."
echo "========================================="
echo ""

# Monitor logs for 60 seconds
timeout 60 docker-compose logs -f batch-processor || true

echo ""
echo "========================================="
echo "RESULTS"
echo "========================================="
echo ""

# Check results
for BATCH in "$BATCH1" "$BATCH2"; do
    echo "Batch: $BATCH"

    LOCK_FILE="$INPUT_DIR/$BATCH/.lock"
    FERTIG_FILE="$INPUT_DIR/$BATCH/.fertig"
    ERROR_FILE="$INPUT_DIR/$BATCH/.error"

    if [ -f "$FERTIG_FILE" ]; then
        echo "  Status: ✓ COMPLETED"
        echo "  Summary:"
        cat "$FERTIG_FILE" | jq '.'
    elif [ -f "$ERROR_FILE" ]; then
        echo "  Status: ✗ ERROR"
        echo "  Error details:"
        cat "$ERROR_FILE" | jq '.'
    elif [ -f "$LOCK_FILE" ]; then
        echo "  Status: ⏳ PROCESSING (or not started yet)"
    else
        echo "  Status: ❓ UNKNOWN"
    fi
    echo ""
done

echo "========================================="
echo "To stop the batch processor:"
echo "  docker-compose --profile batch down"
echo ""
echo "To view live logs:"
echo "  docker-compose logs -f batch-processor"
echo "========================================="
