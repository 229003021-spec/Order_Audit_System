from decimal import Decimal
import pytest

from app.core.exceptions import ValidationError
from app.services.unit_conversion import convert_quantity, convert_rate_to_base


def test_unit_conversions_and_rejections(seeded_base):
    db, _ = seeded_base

    assert convert_quantity(db, Decimal("1"), "kg", "g") == Decimal("1000.0000")
    assert convert_quantity(db, Decimal("1.2"), "kg", "g") == Decimal("1200.0000")
    assert convert_quantity(db, Decimal("10.5"), "litre", "ml") == Decimal("10500.0000")
    assert convert_quantity(db, Decimal("2"), "carton", "packet", packets_per_carton=20) == Decimal("40.0000")
    assert convert_quantity(db, Decimal("40"), "packet", "carton", packets_per_carton=20) == Decimal("2.0000")

    assert convert_rate_to_base(db, Decimal("45.00"), "kg", "g") == Decimal("0.045000")

    # Incompatible units must be rejected
    with pytest.raises(ValidationError):
        convert_quantity(db, Decimal("1"), "kg", "ml")

    with pytest.raises(ValidationError):
        convert_quantity(db, Decimal("5"), "piece", "packet")

    with pytest.raises(ValidationError):
        convert_quantity(db, Decimal("1"), "carton", "packet", packets_per_carton=None)
