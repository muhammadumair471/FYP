from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, UploadFile

from app.fleet.schemas import (
    Category,
    Cities,
    City,
    Document,
    DriverCreate,
    DriverEdit,
    DriverFilter,
    DriverView,
    Fit,
    Payload,
    VehicleCreate,
    VehicleEdit,
    VehicleFilter,
    VehicleView,
)
from app.fleet.service import Fleet
from app.fleet.storage import single_file
from app.models import Driver, Location, PersonalVehicle, Vehicle, VehicleCategory
from app.onboarding.router import Retry, Service
from app.onboarding.schemas import Page, Paging

router = APIRouter(tags=["Vehicles, drivers and private documents"])


@router.get("/locations")
def locations(svc: Service, params: Annotated[Cities, Query()]) -> Page[City]:
    return Fleet(svc, Location).page(params)


@router.get("/vehicle-categories")
def categories(svc: Service, params: Annotated[Paging, Query()]) -> Page[Category]:
    return Fleet(svc, VehicleCategory).page(params)


@router.get("/companies/{company_id}/vehicles", response_model_exclude_none=True)
def list_vehicles(
    company_id: UUID, svc: Service, params: Annotated[VehicleFilter, Query()]
) -> Page[VehicleView]:
    return Fleet(svc, Vehicle, company_id).page(params)


@router.post(
    "/companies/{company_id}/vehicles",
    status_code=201,
    response_model_exclude_none=True,
)
def create_vehicle(
    company_id: UUID, svc: Service, retry: Retry, body: VehicleCreate
) -> VehicleView:
    return Fleet(svc, Vehicle, company_id, write=True).command(
        "create", retry, body=body
    )


@router.get(
    "/companies/{company_id}/vehicles/{vehicle_id}", response_model_exclude_none=True
)
def read_vehicle(company_id: UUID, vehicle_id: UUID, svc: Service) -> VehicleView:
    fleet = Fleet(svc, Vehicle, company_id)
    return fleet.view(fleet.one(vehicle_id))


@router.patch(
    "/companies/{company_id}/vehicles/{vehicle_id}", response_model_exclude_none=True
)
def edit_vehicle(
    company_id: UUID, vehicle_id: UUID, svc: Service, retry: Retry, body: VehicleEdit
) -> VehicleView:
    return Fleet(svc, Vehicle, company_id, write=True).command(
        "edit", retry, vehicle_id, body
    )


@router.delete("/companies/{company_id}/vehicles/{vehicle_id}", status_code=204)
def retire_vehicle(company_id: UUID, vehicle_id: UUID, svc: Service, retry: Retry):
    Fleet(svc, Vehicle, company_id, write=True).command("retire", retry, vehicle_id)


@router.post("/companies/{company_id}/vehicles/{vehicle_id}/capacity-check")
def check_vehicle(
    company_id: UUID, vehicle_id: UUID, svc: Service, body: Payload
) -> Fit:
    return Fleet(svc, Vehicle, company_id).capacity(vehicle_id, body)


@router.get("/companies/{company_id}/vehicles/{vehicle_id}/documents")
def list_vehicle_documents(
    company_id: UUID, vehicle_id: UUID, svc: Service, params: Annotated[Paging, Query()]
) -> Page[Document]:
    return Fleet(svc, Vehicle, company_id, private=True).page(params, vehicle_id)


@router.post(
    "/companies/{company_id}/vehicles/{vehicle_id}/documents",
    status_code=201,
    dependencies=[Depends(single_file)],
)
def upload_vehicle_document(
    company_id: UUID, vehicle_id: UUID, svc: Service, retry: Retry, file: UploadFile
) -> Document:
    return Fleet(svc, Vehicle, company_id, write=True).command(
        "upload", retry, vehicle_id, file=file
    )


@router.get(
    "/companies/{company_id}/vehicles/{vehicle_id}/documents/{document_id}",
    response_class=Response,
)
def download_vehicle_document(
    company_id: UUID, vehicle_id: UUID, svc: Service, document_id: UUID
) -> Response:
    return Fleet(svc, Vehicle, company_id, private=True).download(
        vehicle_id, document_id
    )


@router.delete(
    "/companies/{company_id}/vehicles/{vehicle_id}/documents/{document_id}",
    status_code=204,
)
def retire_vehicle_document(
    company_id: UUID, vehicle_id: UUID, svc: Service, document_id: UUID, retry: Retry
):
    Fleet(svc, Vehicle, company_id, write=True).command(
        "remove_document", retry, vehicle_id, did=document_id
    )


@router.get("/users/me/vehicles", response_model_exclude_none=True)
def list_personal_vehicles(
    svc: Service, params: Annotated[VehicleFilter, Query()]
) -> Page[VehicleView]:
    return Fleet(svc, PersonalVehicle).page(params)


@router.post("/users/me/vehicles", status_code=201, response_model_exclude_none=True)
def create_personal_vehicle(
    svc: Service, retry: Retry, body: VehicleCreate
) -> VehicleView:
    return Fleet(svc, PersonalVehicle, write=True).command("create", retry, body=body)


@router.get("/users/me/vehicles/{vehicle_id}", response_model_exclude_none=True)
def read_personal_vehicle(vehicle_id: UUID, svc: Service) -> VehicleView:
    fleet = Fleet(svc, PersonalVehicle)
    return fleet.view(fleet.one(vehicle_id))


@router.patch("/users/me/vehicles/{vehicle_id}", response_model_exclude_none=True)
def edit_personal_vehicle(
    vehicle_id: UUID, svc: Service, retry: Retry, body: VehicleEdit
) -> VehicleView:
    return Fleet(svc, PersonalVehicle, write=True).command(
        "edit", retry, vehicle_id, body
    )


@router.delete("/users/me/vehicles/{vehicle_id}", status_code=204)
def retire_personal_vehicle(vehicle_id: UUID, svc: Service, retry: Retry):
    Fleet(svc, PersonalVehicle, write=True).command("retire", retry, vehicle_id)


@router.post("/users/me/vehicles/{vehicle_id}/capacity-check")
def check_personal_vehicle(vehicle_id: UUID, svc: Service, body: Payload) -> Fit:
    return Fleet(svc, PersonalVehicle).capacity(vehicle_id, body)


@router.get("/users/me/vehicles/{vehicle_id}/documents")
def list_personal_vehicle_documents(
    vehicle_id: UUID, svc: Service, params: Annotated[Paging, Query()]
) -> Page[Document]:
    return Fleet(svc, PersonalVehicle, private=True).page(params, vehicle_id)


@router.post(
    "/users/me/vehicles/{vehicle_id}/documents",
    status_code=201,
    dependencies=[Depends(single_file)],
)
def upload_personal_vehicle_document(
    vehicle_id: UUID, svc: Service, retry: Retry, file: UploadFile
) -> Document:
    return Fleet(svc, PersonalVehicle, write=True).command(
        "upload", retry, vehicle_id, file=file
    )


@router.get(
    "/users/me/vehicles/{vehicle_id}/documents/{document_id}", response_class=Response
)
def download_personal_vehicle_document(
    vehicle_id: UUID, svc: Service, document_id: UUID
) -> Response:
    return Fleet(svc, PersonalVehicle, private=True).download(vehicle_id, document_id)


@router.delete(
    "/users/me/vehicles/{vehicle_id}/documents/{document_id}", status_code=204
)
def retire_personal_vehicle_document(
    vehicle_id: UUID, svc: Service, document_id: UUID, retry: Retry
):
    Fleet(svc, PersonalVehicle, write=True).command(
        "remove_document", retry, vehicle_id, did=document_id
    )


@router.get("/companies/{company_id}/drivers", response_model_exclude_none=True)
def list_drivers(
    company_id: UUID, svc: Service, params: Annotated[DriverFilter, Query()]
) -> Page[DriverView]:
    return Fleet(svc, Driver, company_id).page(params)


@router.post(
    "/companies/{company_id}/drivers", status_code=201, response_model_exclude_none=True
)
def create_driver(
    company_id: UUID, svc: Service, retry: Retry, body: DriverCreate
) -> DriverView:
    return Fleet(svc, Driver, company_id, write=True).command(
        "create", retry, body=body
    )


@router.get(
    "/companies/{company_id}/drivers/{driver_id}", response_model_exclude_none=True
)
def read_driver(company_id: UUID, driver_id: UUID, svc: Service) -> DriverView:
    fleet = Fleet(svc, Driver, company_id)
    return fleet.view(fleet.one(driver_id))


@router.patch(
    "/companies/{company_id}/drivers/{driver_id}", response_model_exclude_none=True
)
def edit_driver(
    company_id: UUID, driver_id: UUID, svc: Service, retry: Retry, body: DriverEdit
) -> DriverView:
    return Fleet(svc, Driver, company_id, write=True).command(
        "edit", retry, driver_id, body
    )


@router.delete("/companies/{company_id}/drivers/{driver_id}", status_code=204)
def retire_driver(company_id: UUID, driver_id: UUID, svc: Service, retry: Retry):
    Fleet(svc, Driver, company_id, write=True).command("retire", retry, driver_id)


@router.get("/companies/{company_id}/drivers/{driver_id}/documents")
def list_driver_documents(
    company_id: UUID, driver_id: UUID, svc: Service, params: Annotated[Paging, Query()]
) -> Page[Document]:
    return Fleet(svc, Driver, company_id, private=True).page(params, driver_id)


@router.post(
    "/companies/{company_id}/drivers/{driver_id}/documents",
    status_code=201,
    dependencies=[Depends(single_file)],
)
def upload_driver_document(
    company_id: UUID, driver_id: UUID, svc: Service, retry: Retry, file: UploadFile
) -> Document:
    return Fleet(svc, Driver, company_id, write=True).command(
        "upload", retry, driver_id, file=file
    )


@router.get(
    "/companies/{company_id}/drivers/{driver_id}/documents/{document_id}",
    response_class=Response,
)
def download_driver_document(
    company_id: UUID, driver_id: UUID, svc: Service, document_id: UUID
) -> Response:
    return Fleet(svc, Driver, company_id, private=True).download(driver_id, document_id)


@router.delete(
    "/companies/{company_id}/drivers/{driver_id}/documents/{document_id}",
    status_code=204,
)
def retire_driver_document(
    company_id: UUID, driver_id: UUID, svc: Service, document_id: UUID, retry: Retry
):
    Fleet(svc, Driver, company_id, write=True).command(
        "remove_document", retry, driver_id, did=document_id
    )
