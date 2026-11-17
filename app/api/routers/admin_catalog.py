"""Admin: rooms, photos, categories, amenities, services."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, Response, UploadFile, status

from app.core.deps import get_admin_catalog_service, require_admin
from app.schemas.catalog import (
    AmenityIn,
    AmenityOut,
    CategoryIn,
    CategoryOut,
    PhotoOut,
    PhotoUrlIn,
    RoomIn,
    RoomOut,
    ServiceIn,
    ServiceOut,
)
from app.services.admin_catalog_service import AdminCatalogService

router = APIRouter(prefix="/api/admin", tags=["admin: catalog"], dependencies=[Depends(require_admin)])

NO_CONTENT = status.HTTP_204_NO_CONTENT


# ------------------------------------------------------------------ rooms
@router.get("/rooms", response_model=list[RoomOut])
def list_rooms(svc: AdminCatalogService = Depends(get_admin_catalog_service)):
    return svc.rooms()


@router.post("/rooms", response_model=RoomOut, status_code=status.HTTP_201_CREATED)
def create_room(body: RoomIn, svc: AdminCatalogService = Depends(get_admin_catalog_service)):
    return svc.create_room(body)


@router.put("/rooms/{room_id}", response_model=RoomOut)
def update_room(room_id: int, body: RoomIn, svc: AdminCatalogService = Depends(get_admin_catalog_service)):
    return svc.update_room(room_id, body)


@router.delete("/rooms/{room_id}", status_code=NO_CONTENT)
def delete_room(room_id: int, svc: AdminCatalogService = Depends(get_admin_catalog_service)):
    svc.delete_room(room_id)
    return Response(status_code=NO_CONTENT)


@router.post("/rooms/{room_id}/photos", response_model=PhotoOut, status_code=status.HTTP_201_CREATED)
async def upload_photo(
    room_id: int, file: UploadFile = File(...), svc: AdminCatalogService = Depends(get_admin_catalog_service)
):
    content = await file.read()
    return svc.upload_photo(room_id, file.filename or "", content)


@router.post("/rooms/{room_id}/photos/url", response_model=PhotoOut, status_code=status.HTTP_201_CREATED)
def add_photo_url(room_id: int, body: PhotoUrlIn, svc: AdminCatalogService = Depends(get_admin_catalog_service)):
    return svc.add_photo_url(room_id, body.url)


@router.delete("/photos/{photo_id}", status_code=NO_CONTENT)
def delete_photo(photo_id: int, svc: AdminCatalogService = Depends(get_admin_catalog_service)):
    svc.delete_photo(photo_id)
    return Response(status_code=NO_CONTENT)


# ------------------------------------------------------------- categories
@router.get("/categories", response_model=list[CategoryOut])
def list_categories(svc: AdminCatalogService = Depends(get_admin_catalog_service)):
    return svc.categories()


@router.post("/categories", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
def create_category(body: CategoryIn, svc: AdminCatalogService = Depends(get_admin_catalog_service)):
    return svc.create_category(body)


@router.put("/categories/{category_id}", response_model=CategoryOut)
def update_category(category_id: int, body: CategoryIn, svc: AdminCatalogService = Depends(get_admin_catalog_service)):
    return svc.update_category(category_id, body)


@router.delete("/categories/{category_id}", status_code=NO_CONTENT)
def delete_category(category_id: int, svc: AdminCatalogService = Depends(get_admin_catalog_service)):
    svc.delete_category(category_id)
    return Response(status_code=NO_CONTENT)


# -------------------------------------------------------------- amenities
@router.get("/amenities", response_model=list[AmenityOut])
def list_amenities(svc: AdminCatalogService = Depends(get_admin_catalog_service)):
    return svc.amenities()


@router.post("/amenities", response_model=AmenityOut, status_code=status.HTTP_201_CREATED)
def create_amenity(body: AmenityIn, svc: AdminCatalogService = Depends(get_admin_catalog_service)):
    return svc.create_amenity(body)


@router.put("/amenities/{amenity_id}", response_model=AmenityOut)
def update_amenity(amenity_id: int, body: AmenityIn, svc: AdminCatalogService = Depends(get_admin_catalog_service)):
    return svc.update_amenity(amenity_id, body)


@router.delete("/amenities/{amenity_id}", status_code=NO_CONTENT)
def delete_amenity(amenity_id: int, svc: AdminCatalogService = Depends(get_admin_catalog_service)):
    svc.delete_amenity(amenity_id)
    return Response(status_code=NO_CONTENT)


# --------------------------------------------------------------- services
@router.get("/services", response_model=list[ServiceOut])
def list_services(svc: AdminCatalogService = Depends(get_admin_catalog_service)):
    return svc.services()


@router.post("/services", response_model=ServiceOut, status_code=status.HTTP_201_CREATED)
def create_service(body: ServiceIn, svc: AdminCatalogService = Depends(get_admin_catalog_service)):
    return svc.create_service(body)


@router.put("/services/{service_id}", response_model=ServiceOut)
def update_service(service_id: int, body: ServiceIn, svc: AdminCatalogService = Depends(get_admin_catalog_service)):
    return svc.update_service(service_id, body)


@router.delete("/services/{service_id}", status_code=NO_CONTENT)
def delete_service(service_id: int, svc: AdminCatalogService = Depends(get_admin_catalog_service)):
    svc.delete_service(service_id)
    return Response(status_code=NO_CONTENT)
