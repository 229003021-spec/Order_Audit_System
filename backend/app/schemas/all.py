from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


def _validate_email_str(v: str) -> str:
    cleaned = v.strip().lower()
    if "@" not in cleaned or "." not in cleaned.split("@", 1)[-1] or " " in cleaned:
        raise ValueError("Invalid email address")
    return cleaned


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Auth ---
class LoginRequest(BaseModel):
    username: str
    password: str


class RoleOut(ORMModel):
    id: int
    name: str
    description: Optional[str] = None


class UserOut(ORMModel):
    id: int
    username: str
    email: str
    full_name: str
    role_name: str
    is_active: bool


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    email: str = Field(min_length=5, max_length=128)
    full_name: str = Field(min_length=2, max_length=128)
    password: str = Field(min_length=8, max_length=128)
    role_name: str
    is_active: bool = True

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if " " in cleaned or not cleaned.replace("_", "").replace("-", "").replace(".", "").isalnum():
            raise ValueError("Username must contain only letters, digits, '_', '-', or '.'")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        return _validate_email_str(v)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters")
        return cleaned


class UserUpdate(BaseModel):
    email: Optional[str] = Field(default=None, min_length=5, max_length=128)
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=128)
    role_name: Optional[str] = None
    is_active: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: Optional[str]) -> Optional[str]:
        return _validate_email_str(v) if v is not None else None

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters")
        return cleaned


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Masters ---
class BusinessSettingUpdate(BaseModel):
    company_name: Optional[str] = None
    gstin: Optional[str] = None
    address: Optional[str] = None
    state: Optional[str] = None
    state_code: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    invoice_prefix: Optional[str] = None
    current_financial_year: Optional[str] = None
    variance_tolerance_pct: Optional[Decimal] = None
    allow_backorder: Optional[bool] = None


class BusinessSettingOut(ORMModel):
    id: int
    company_name: str
    gstin: str
    address: str
    state: str
    state_code: str
    phone: str
    email: str
    invoice_prefix: str
    current_financial_year: str
    variance_tolerance_pct: Decimal
    allow_backorder: bool


class GstRateCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    rate_percent: Decimal = Field(ge=0, le=28)
    hsn_code: Optional[str] = None
    description: Optional[str] = None
    is_active: bool = True


class GstRateUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    rate_percent: Optional[Decimal] = Field(default=None, ge=0, le=28)
    hsn_code: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class ProductCreate(BaseModel):
    name: str
    sku: str
    category_id: Optional[int] = None
    gst_rate_id: Optional[int] = None
    pack_size_label: str = "200 g"
    pack_weight_grams: Decimal = Decimal("200")
    packets_per_carton: int = 20
    selling_price: Decimal = Field(gt=0)
    gst_rate: Decimal = Field(ge=0, default=Decimal("5.00"))
    hsn_code: str = "21069099"
    unit_id: int
    reorder_level: Decimal = Field(ge=0, default=Decimal("50"))


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    gst_rate_id: Optional[int] = None
    pack_size_label: Optional[str] = None
    packets_per_carton: Optional[int] = None
    selling_price: Optional[Decimal] = None
    gst_rate: Optional[Decimal] = None
    hsn_code: Optional[str] = None
    reorder_level: Optional[Decimal] = None
    is_active: Optional[bool] = None


class CustomerCreate(BaseModel):
    name: str
    customer_type: Literal["RETAILER", "DISTRIBUTOR"] = "RETAILER"
    gstin: Optional[str] = None
    billing_address: str
    state: str
    state_code: str
    contact_name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    assigned_salesman_id: Optional[int] = None
    credit_terms_days: int = 30


class SupplierCreate(BaseModel):
    name: str
    gstin: Optional[str] = None
    address: str
    state: str
    state_code: str = "33"
    contact_name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None


class RawMaterialCreate(BaseModel):
    name: str
    sku: str
    base_unit_id: int
    display_unit_code: str = "kg"
    reorder_level_base: Decimal = Decimal("0")
    valuation_method: str = "WEIGHTED_AVERAGE"


class PackagingMaterialCreate(BaseModel):
    name: str
    sku: str
    base_unit_id: int
    default_purchase_rate: Decimal = Decimal("0")
    reorder_level_base: Decimal = Decimal("0")


# --- Inventory & Purchases ---
class StockAdjustmentCreate(BaseModel):
    item_category: Literal["RAW_MATERIAL", "PACKAGING_MATERIAL", "FINISHED_GOOD"]
    item_id: int
    quantity_delta_base: Decimal
    reason: str
    adjustment_date: date
    unit_cost_base: Optional[Decimal] = None
    require_approval: bool = False


class StockAdjustmentRejectRequest(BaseModel):
    reason: str


class PurchaseItemInput(BaseModel):
    item_category: Literal["RAW_MATERIAL", "PACKAGING_MATERIAL"]
    item_id: int
    quantity: Decimal = Field(gt=0)
    unit_code: str
    unit_rate: Decimal = Field(ge=0)


class PurchaseCreate(BaseModel):
    supplier_id: int
    purchase_date: date
    reference_number: Optional[str] = None
    notes: Optional[str] = None
    items: list[PurchaseItemInput]
    post_immediately: bool = True


# --- BOM & Production ---
class BOMItemInput(BaseModel):
    item_category: Literal["RAW_MATERIAL", "PACKAGING_MATERIAL"]
    item_id: int
    standard_quantity: Decimal = Field(gt=0)
    unit_code: str


class BOMCreate(BaseModel):
    product_id: int
    version: str
    batch_size_label: str = "1 Standard Batch"
    expected_output_qty: Decimal = Field(gt=0)
    expected_output_unit_code: str = "packet"
    effective_date: date
    is_active: bool = True
    notes: Optional[str] = None
    items: list[BOMItemInput]


class ProductionMaterialInput(BaseModel):
    item_category: Literal["RAW_MATERIAL", "PACKAGING_MATERIAL"]
    item_id: int
    actual_qty: Decimal = Field(ge=0)
    damaged_qty: Decimal = Field(ge=0, default=Decimal("0"))
    unit_code: Optional[str] = None


class ProductionExpenseInput(BaseModel):
    expense_type: Literal["LABOUR", "GAS_POWER", "OTHER_OVERHEAD"]
    description: str
    amount: Decimal = Field(gt=0)
    expense_date: Optional[date] = None


class ProductionRunCreate(BaseModel):
    product_id: int
    bom_id: Optional[int] = None
    batch_multiplier: Decimal = Field(gt=0, default=Decimal("1"))
    production_date: date
    actual_good_output_qty: Decimal = Field(ge=0)
    scrap_wastage_qty: Decimal = Field(ge=0, default=Decimal("0"))
    supervisor_id: Optional[int] = None
    notes: Optional[str] = None
    material_consumptions: list[ProductionMaterialInput]
    expenses: Optional[list[ProductionExpenseInput]] = None
    idempotency_key: Optional[str] = None
    post_immediately: bool = True


class ProductionReverseRequest(BaseModel):
    reason: str


# --- Orders, Invoices, Dispatches, Payments ---
class OrderItemInput(BaseModel):
    product_id: int
    quantity: Decimal = Field(gt=0)
    unit_code: str = "packet"
    unit_price: Optional[Decimal] = None


class OrderCreate(BaseModel):
    customer_id: int
    order_date: date
    items: list[OrderItemInput]
    notes: Optional[str] = None
    idempotency_key: Optional[str] = None
    submit_immediately: bool = True


class OrderEditInput(BaseModel):
    items: list[OrderItemInput]
    notes: Optional[str] = None


class OrderRejectRequest(BaseModel):
    reason: str


class InvoiceCreateRequest(BaseModel):
    order_id: int
    invoice_date: date


class InvoiceCancelRequest(BaseModel):
    reason: str
    credit_date: date


class DispatchItemInput(BaseModel):
    invoice_item_id: Optional[int] = None
    product_id: int
    quantity: Decimal = Field(gt=0)


class DispatchCreateRequest(BaseModel):
    invoice_id: int
    dispatch_date: date
    reference_number: Optional[str] = None
    notes: Optional[str] = None
    items: Optional[list[DispatchItemInput]] = None


class PaymentAllocationInput(BaseModel):
    invoice_id: int
    amount: Decimal = Field(gt=0)


class PaymentCreateRequest(BaseModel):
    customer_id: int
    payment_date: date
    amount: Decimal = Field(gt=0)
    payment_method: str = "BANK_TRANSFER"
    transaction_reference: Optional[str] = None
    notes: Optional[str] = None
    allocations: Optional[list[PaymentAllocationInput]] = None
