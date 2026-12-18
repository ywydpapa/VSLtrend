from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import TypeVar
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import database, models, schemas


@asynccontextmanager
async def lifespan(_: FastAPI):
    database.init_db()
    yield


app = FastAPI(
    title="Ship Supply Order Management API",
    description="선박용 선용품 공급업체·품목·발주 관리 API",
    version="0.1.0",
    lifespan=lifespan,
)


ModelT = TypeVar("ModelT", bound=database.Base)


def get_or_404(db: Session, model: type[ModelT], obj_id: int, detail: str) -> ModelT:
    obj = db.get(model, obj_id)
    if obj is None:
        raise HTTPException(status_code=404, detail=detail)
    return obj


def apply_updates(obj: database.Base, payload: BaseModel) -> None:
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(obj, field, value)


def commit_or_conflict(db: Session, detail: str) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=detail) from exc


STATIC_DIR = Path(__file__).resolve().parent / "static"


@app.get("/", include_in_schema=False)
def dashboard() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post(
    "/api/v1/vessels",
    response_model=schemas.VesselRead,
    status_code=status.HTTP_201_CREATED,
    tags=["vessels"],
)
def create_vessel(payload: schemas.VesselCreate, db: Session = Depends(database.get_db)):
    vessel = models.Vessel(**payload.model_dump())
    db.add(vessel)
    commit_or_conflict(db, "IMO number is already registered.")
    db.refresh(vessel)
    return vessel


@app.get("/api/v1/vessels", response_model=list[schemas.VesselRead], tags=["vessels"])
def list_vessels(
    q: str | None = Query(default=None, min_length=1),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(database.get_db),
):
    statement = select(models.Vessel).order_by(models.Vessel.name)
    if q is not None:
        pattern = f"%{q}%"
        statement = statement.where(
            or_(models.Vessel.name.ilike(pattern), models.Vessel.imo_number.ilike(pattern))
        )
    return db.scalars(statement.offset(offset).limit(limit)).all()


@app.get(
    "/api/v1/vessels/{vessel_id}",
    response_model=schemas.VesselRead,
    tags=["vessels"],
)
def get_vessel(vessel_id: int, db: Session = Depends(database.get_db)):
    return get_or_404(db, models.Vessel, vessel_id, "Vessel not found.")


@app.patch(
    "/api/v1/vessels/{vessel_id}",
    response_model=schemas.VesselRead,
    tags=["vessels"],
)
def update_vessel(
    vessel_id: int,
    payload: schemas.VesselUpdate,
    db: Session = Depends(database.get_db),
):
    vessel = get_or_404(db, models.Vessel, vessel_id, "Vessel not found.")
    apply_updates(vessel, payload)
    commit_or_conflict(db, "IMO number is already registered.")
    db.refresh(vessel)
    return vessel


@app.post(
    "/api/v1/suppliers",
    response_model=schemas.SupplierRead,
    status_code=status.HTTP_201_CREATED,
    tags=["suppliers"],
)
def create_supplier(
    payload: schemas.SupplierCreate, db: Session = Depends(database.get_db)
):
    supplier = models.Supplier(**payload.model_dump())
    db.add(supplier)
    db.commit()
    db.refresh(supplier)
    return supplier


@app.get(
    "/api/v1/suppliers",
    response_model=list[schemas.SupplierRead],
    tags=["suppliers"],
)
def list_suppliers(
    q: str | None = Query(default=None, min_length=1),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(database.get_db),
):
    statement = select(models.Supplier).order_by(models.Supplier.name)
    if q is not None:
        statement = statement.where(models.Supplier.name.ilike(f"%{q}%"))
    return db.scalars(statement.offset(offset).limit(limit)).all()


@app.get(
    "/api/v1/suppliers/{supplier_id}",
    response_model=schemas.SupplierRead,
    tags=["suppliers"],
)
def get_supplier(supplier_id: int, db: Session = Depends(database.get_db)):
    return get_or_404(db, models.Supplier, supplier_id, "Supplier not found.")


@app.patch(
    "/api/v1/suppliers/{supplier_id}",
    response_model=schemas.SupplierRead,
    tags=["suppliers"],
)
def update_supplier(
    supplier_id: int,
    payload: schemas.SupplierUpdate,
    db: Session = Depends(database.get_db),
):
    supplier = get_or_404(db, models.Supplier, supplier_id, "Supplier not found.")
    apply_updates(supplier, payload)
    db.commit()
    db.refresh(supplier)
    return supplier


@app.post(
    "/api/v1/items",
    response_model=schemas.CatalogItemRead,
    status_code=status.HTTP_201_CREATED,
    tags=["catalog"],
)
def create_catalog_item(
    payload: schemas.CatalogItemCreate, db: Session = Depends(database.get_db)
):
    item = models.CatalogItem(**payload.model_dump())
    db.add(item)
    commit_or_conflict(db, "Item code is already registered.")
    db.refresh(item)
    return item


@app.get(
    "/api/v1/items",
    response_model=list[schemas.CatalogItemRead],
    tags=["catalog"],
)
def list_catalog_items(
    q: str | None = Query(default=None, min_length=1),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(database.get_db),
):
    statement = select(models.CatalogItem).order_by(models.CatalogItem.name)
    if q is not None:
        pattern = f"%{q}%"
        statement = statement.where(
            or_(models.CatalogItem.name.ilike(pattern), models.CatalogItem.code.ilike(pattern))
        )
    return db.scalars(statement.offset(offset).limit(limit)).all()


@app.get(
    "/api/v1/items/{item_id}",
    response_model=schemas.CatalogItemRead,
    tags=["catalog"],
)
def get_catalog_item(item_id: int, db: Session = Depends(database.get_db)):
    return get_or_404(db, models.CatalogItem, item_id, "Catalog item not found.")


@app.patch(
    "/api/v1/items/{item_id}",
    response_model=schemas.CatalogItemRead,
    tags=["catalog"],
)
def update_catalog_item(
    item_id: int,
    payload: schemas.CatalogItemUpdate,
    db: Session = Depends(database.get_db),
):
    item = get_or_404(db, models.CatalogItem, item_id, "Catalog item not found.")
    apply_updates(item, payload)
    commit_or_conflict(db, "Item code is already registered.")
    db.refresh(item)
    return item


@app.post(
    "/api/v1/orders",
    response_model=schemas.PurchaseOrderRead,
    status_code=status.HTTP_201_CREATED,
    tags=["orders"],
)
def create_purchase_order(
    payload: schemas.PurchaseOrderCreate, db: Session = Depends(database.get_db)
):
    get_or_404(db, models.Vessel, payload.vessel_id, "Vessel not found.")
    get_or_404(db, models.Supplier, payload.supplier_id, "Supplier not found.")

    item_ids = {line.catalog_item_id for line in payload.items}
    catalog_items = {
        item.id: item
        for item in db.scalars(
            select(models.CatalogItem).where(models.CatalogItem.id.in_(item_ids))
        ).all()
    }

    order_items = []
    for line in payload.items:
        catalog_item = catalog_items.get(line.catalog_item_id)
        if catalog_item is None:
            raise HTTPException(
                status_code=404,
                detail=f"Catalog item {line.catalog_item_id} not found.",
            )
        order_items.append(
            models.PurchaseOrderItem(
                catalog_item_id=catalog_item.id,
                item_code=catalog_item.code,
                item_name=catalog_item.name,
                unit=catalog_item.unit,
                quantity=line.quantity,
                unit_price=(
                    line.unit_price
                    if line.unit_price is not None
                    else catalog_item.default_unit_price
                ),
            )
        )

    order = models.PurchaseOrder(
        order_number=f"PO-{datetime.now(timezone.utc):%Y%m%d}-{uuid4().hex[:8].upper()}",
        vessel_id=payload.vessel_id,
        supplier_id=payload.supplier_id,
        currency=payload.currency.upper(),
        required_date=payload.required_date,
        notes=payload.notes,
        items=order_items,
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


@app.get(
    "/api/v1/orders",
    response_model=list[schemas.PurchaseOrderRead],
    tags=["orders"],
)
def list_purchase_orders(
    order_status: schemas.OrderStatus | None = Query(default=None, alias="status"),
    vessel_id: int | None = Query(default=None, gt=0),
    supplier_id: int | None = Query(default=None, gt=0),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(database.get_db),
):
    statement = select(models.PurchaseOrder).order_by(models.PurchaseOrder.created_at.desc())
    if order_status is not None:
        statement = statement.where(models.PurchaseOrder.status == order_status.value)
    if vessel_id is not None:
        statement = statement.where(models.PurchaseOrder.vessel_id == vessel_id)
    if supplier_id is not None:
        statement = statement.where(models.PurchaseOrder.supplier_id == supplier_id)
    return db.scalars(statement.offset(offset).limit(limit)).all()


@app.get(
    "/api/v1/orders/{order_id}",
    response_model=schemas.PurchaseOrderRead,
    tags=["orders"],
)
def get_purchase_order(order_id: int, db: Session = Depends(database.get_db)):
    return get_or_404(db, models.PurchaseOrder, order_id, "Purchase order not found.")


ORDER_TRANSITIONS = {
    schemas.OrderStatus.DRAFT: {schemas.OrderStatus.SUBMITTED, schemas.OrderStatus.CANCELLED},
    schemas.OrderStatus.SUBMITTED: {schemas.OrderStatus.APPROVED, schemas.OrderStatus.CANCELLED},
    schemas.OrderStatus.APPROVED: {schemas.OrderStatus.ORDERED, schemas.OrderStatus.CANCELLED},
    schemas.OrderStatus.ORDERED: {schemas.OrderStatus.RECEIVED, schemas.OrderStatus.CANCELLED},
    schemas.OrderStatus.RECEIVED: set(),
    schemas.OrderStatus.CANCELLED: set(),
}


@app.patch(
    "/api/v1/orders/{order_id}/status",
    response_model=schemas.PurchaseOrderRead,
    tags=["orders"],
)
def update_purchase_order_status(
    order_id: int,
    payload: schemas.OrderStatusUpdate,
    db: Session = Depends(database.get_db),
):
    order = get_or_404(db, models.PurchaseOrder, order_id, "Purchase order not found.")

    current_status = schemas.OrderStatus(order.status)
    if payload.status not in ORDER_TRANSITIONS[current_status]:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot change order status from '{current_status.value}' to '{payload.status.value}'.",
        )

    order.status = payload.status.value
    db.commit()
    db.refresh(order)
    return order
