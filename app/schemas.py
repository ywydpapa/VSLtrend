from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, computed_field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class VesselCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    imo_number: Optional[str] = Field(default=None, min_length=7, max_length=7)
    flag: Optional[str] = Field(default=None, max_length=80)


class VesselUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    imo_number: Optional[str] = Field(default=None, min_length=7, max_length=7)
    flag: Optional[str] = Field(default=None, max_length=80)


class VesselRead(VesselCreate, ORMModel):
    id: int
    created_at: datetime
    updated_at: datetime


class SupplierCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    contact_name: Optional[str] = Field(default=None, max_length=120)
    email: Optional[str] = Field(default=None, max_length=254)
    phone: Optional[str] = Field(default=None, max_length=40)
    address: Optional[str] = Field(default=None, max_length=300)


class SupplierUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    contact_name: Optional[str] = Field(default=None, max_length=120)
    email: Optional[str] = Field(default=None, max_length=254)
    phone: Optional[str] = Field(default=None, max_length=40)
    address: Optional[str] = Field(default=None, max_length=300)


class SupplierRead(SupplierCreate, ORMModel):
    id: int
    created_at: datetime
    updated_at: datetime


class CatalogItemCreate(BaseModel):
    code: str = Field(min_length=1, max_length=60)
    name: str = Field(min_length=1, max_length=180)
    unit: str = Field(min_length=1, max_length=30)
    description: Optional[str] = None
    default_unit_price: Decimal = Field(
        default=Decimal("0"), ge=0, max_digits=12, decimal_places=2
    )


class CatalogItemUpdate(BaseModel):
    code: Optional[str] = Field(default=None, min_length=1, max_length=60)
    name: Optional[str] = Field(default=None, min_length=1, max_length=180)
    unit: Optional[str] = Field(default=None, min_length=1, max_length=30)
    description: Optional[str] = None
    default_unit_price: Optional[Decimal] = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )


class CatalogItemRead(CatalogItemCreate, ORMModel):
    id: int
    created_at: datetime
    updated_at: datetime


class OrderStatus(StrEnum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    APPROVED = "approved"
    ORDERED = "ordered"
    RECEIVED = "received"
    CANCELLED = "cancelled"


class OrderStatusUpdate(BaseModel):
    status: OrderStatus


class PurchaseOrderItemCreate(BaseModel):
    catalog_item_id: int = Field(gt=0)
    quantity: Decimal = Field(gt=0, max_digits=12, decimal_places=3)
    unit_price: Optional[Decimal] = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )


class PurchaseOrderItemRead(ORMModel):
    id: int
    catalog_item_id: int
    item_code: str
    item_name: str
    unit: str
    quantity: Decimal
    unit_price: Decimal

    @computed_field
    @property
    def line_total(self) -> Decimal:
        return (self.quantity * self.unit_price).quantize(Decimal("0.01"))


class PurchaseOrderCreate(BaseModel):
    vessel_id: int = Field(gt=0)
    supplier_id: int = Field(gt=0)
    currency: str = Field(default="KRW", min_length=3, max_length=3)
    required_date: Optional[date] = None
    notes: Optional[str] = None
    items: list[PurchaseOrderItemCreate] = Field(min_length=1)


class PurchaseOrderRead(ORMModel):
    id: int
    order_number: str
    vessel_id: int
    supplier_id: int
    status: OrderStatus
    currency: str
    required_date: Optional[date]
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime
    items: list[PurchaseOrderItemRead]

    @computed_field
    @property
    def total_amount(self) -> Decimal:
        return sum(
            (item.line_total for item in self.items), Decimal("0")
        ).quantize(Decimal("0.01"))
