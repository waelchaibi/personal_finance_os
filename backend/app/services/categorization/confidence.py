from decimal import Decimal

# Temporary bands. Calibrate against a local sample after extraction repair.
HIGH_CONFIDENCE = Decimal("0.9000")
MEDIUM_CONFIDENCE = Decimal("0.7000")
PREFILL_MINIMUM = MEDIUM_CONFIDENCE
MANUAL_CONFIDENCE = Decimal("1.0000")
MERCHANT_MAX_LENGTH = 200
