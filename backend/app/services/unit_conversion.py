from decimal import Decimal, ROUND_HALF_UP
from typing import Optional
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationError
from app.models.masters import Unit

# Built-in fallback conversions when unit rows are referenced directly
STANDARD_CONVERSIONS = {
    "g": ("mass", "g", Decimal("1")),
    "kg": ("mass", "g", Decimal("1000")),
    "ml": ("volume", "ml", Decimal("1")),
    "litre": ("volume", "ml", Decimal("1000")),
    "l": ("volume", "ml", Decimal("1000")),
    "piece": ("count", "piece", Decimal("1")),
    "pcs": ("count", "piece", Decimal("1")),
    "packet": ("pack", "packet", Decimal("1")),
    "pkt": ("pack", "packet", Decimal("1")),
}


def quantize_qty(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def quantize_money(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def quantize_rate(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)


def _lookup_unit(db: Session, unit_code: str) -> tuple[str, str, Decimal]:
    norm = unit_code.strip().lower()
    unit_row: Optional[Unit] = db.query(Unit).filter(Unit.code == norm).first()
    if unit_row:
        return unit_row.dimension, unit_row.base_unit_code, Decimal(unit_row.conversion_to_base)
    if norm in STANDARD_CONVERSIONS:
        return STANDARD_CONVERSIONS[norm]
    raise ValidationError(f"Unknown unit code '{unit_code}'")


def convert_quantity(
    db: Session,
    quantity: Decimal,
    from_unit_code: str,
    to_unit_code: str,
    *,
    packets_per_carton: Optional[int] = None,
) -> Decimal:
    """
    Convert quantity between compatible units using Decimal arithmetic.
    Rejects incompatible dimensions (e.g. kg -> ml, piece -> packet without packaging config).
    Supports carton <-> packet when packets_per_carton is explicitly provided.
    """
    from_code = from_unit_code.strip().lower()
    to_code = to_unit_code.strip().lower()

    if from_code == to_code:
        return quantize_qty(Decimal(quantity))

    # Special explicit packaging relationship: carton <-> packet
    if {from_code, to_code} == {"carton", "packet"}:
        if not packets_per_carton or packets_per_carton <= 0:
            raise ValidationError(
                "Cannot convert between 'carton' and 'packet' without a valid packets_per_carton packaging configuration."
            )
        factor = Decimal(packets_per_carton)
        if from_code == "carton" and to_code == "packet":
            return quantize_qty(Decimal(quantity) * factor)
        return quantize_qty(Decimal(quantity) / factor)

    from_dim, from_base, from_factor = _lookup_unit(db, from_code)
    to_dim, to_base, to_factor = _lookup_unit(db, to_code)

    if from_dim != to_dim or from_base != to_base:
        raise ValidationError(
            f"Incompatible unit conversion from '{from_unit_code}' ({from_dim}) to '{to_unit_code}' ({to_dim})."
        )

    base_qty = Decimal(quantity) * from_factor
    target_qty = base_qty / to_factor
    return quantize_qty(target_qty)


def to_base_unit(
    db: Session,
    quantity: Decimal,
    unit_code: str,
    expected_base_unit_code: str,
    *,
    packets_per_carton: Optional[int] = None,
) -> Decimal:
    return convert_quantity(
        db,
        quantity,
        unit_code,
        expected_base_unit_code,
        packets_per_carton=packets_per_carton,
    )


def convert_rate_to_base(
    db: Session,
    unit_rate: Decimal,
    from_unit_code: str,
    base_unit_code: str,
    *,
    packets_per_carton: Optional[int] = None,
) -> Decimal:
    """Convert price per `from_unit_code` into price per `base_unit_code`."""
    one_from_in_base = convert_quantity(
        db,
        Decimal("1"),
        from_unit_code,
        base_unit_code,
        packets_per_carton=packets_per_carton,
    )
    if one_from_in_base <= Decimal("0"):
        raise ValidationError("Conversion factor must be positive")
    return quantize_rate(Decimal(unit_rate) / one_from_in_base)
