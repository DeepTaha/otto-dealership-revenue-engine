#!/usr/bin/env python3
from __future__ import annotations

import asyncio
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.db import SessionLocal
from src.models import Customer, Organisation, OrganisationPhoneNumber, Vehicle

ORG_SLUG = "default"
RETELL_TO_NUMBER = "+18145264507"
CALLER_FROM_NUMBER = "+19192131672"

CUSTOMER_PROFILE = {
    "first_name": "Avery",
    "last_name": "Morgan",
    "date_of_birth": date(1988, 4, 17),
    "primary_phone_e164": CALLER_FROM_NUMBER,
    "email": "avery.morgan@example.com",
    "sms_consent": True,
    "email_consent": True,
    "phone_consent": True,
    "notes": "Fake Retell webhook test profile.",
}


@dataclass(frozen=True)
class VehicleSeed:
    registration_plate: str
    vin: str
    make: str
    model: str
    year: int
    last_service_at: date
    next_service_due_at: date


VEHICLE_PROFILES = (
    VehicleSeed(
        registration_plate="NC-AVM-4721",
        vin="1HGCV1F34NA000472",
        make="Honda",
        model="Accord",
        year=2022,
        last_service_at=date(2025, 12, 10),
        next_service_due_at=date(2026, 6, 15),
    ),
    VehicleSeed(
        registration_plate="NC-AVM-8135",
        vin="5NMS3CAD8LH000813",
        make="Hyundai",
        model="Santa Fe",
        year=2020,
        last_service_at=date(2025, 9, 22),
        next_service_due_at=date(2026, 8, 1),
    ),
)


async def get_default_organisation(session: AsyncSession) -> Organisation:
    org = await session.scalar(select(Organisation).where(Organisation.slug == ORG_SLUG))
    if org is None:
        raise RuntimeError(
            f'Organisation with slug "{ORG_SLUG}" was not found. '
            "Create the default organisation before seeding Retell mock data."
        )
    return org


async def upsert_retell_phone(
    session: AsyncSession,
    org: Organisation,
) -> OrganisationPhoneNumber:
    org_phone = await session.scalar(
        select(OrganisationPhoneNumber).where(
            OrganisationPhoneNumber.phone_number_e164 == RETELL_TO_NUMBER
        )
    )
    if org_phone is None:
        org_phone = OrganisationPhoneNumber(
            org_id=org.id,
            phone_number_e164=RETELL_TO_NUMBER,
        )
        session.add(org_phone)

    org_phone.org_id = org.id
    org_phone.label = "Retell test line"
    org_phone.retell_agent_id = None
    org_phone.is_active = True
    return org_phone


async def upsert_customer(session: AsyncSession, org: Organisation) -> Customer:
    customer = await session.scalar(
        select(Customer).where(
            Customer.org_id == org.id,
            Customer.primary_phone_e164 == CALLER_FROM_NUMBER,
        )
    )
    if customer is None:
        customer = Customer(org_id=org.id)
        session.add(customer)

    for field_name, value in CUSTOMER_PROFILE.items():
        setattr(customer, field_name, value)
    return customer


async def upsert_vehicle(
    session: AsyncSession,
    org: Organisation,
    customer: Customer,
    seed: VehicleSeed,
) -> Vehicle:
    vehicle = await session.scalar(
        select(Vehicle).where(
            Vehicle.org_id == org.id,
            Vehicle.registration_plate == seed.registration_plate,
        )
    )
    if vehicle is None:
        vehicle = Vehicle(
            org_id=org.id,
            customer_id=customer.id,
            registration_plate=seed.registration_plate,
        )
        session.add(vehicle)

    vehicle.org_id = org.id
    vehicle.customer_id = customer.id
    vehicle.registration_plate = seed.registration_plate
    vehicle.vin = seed.vin
    vehicle.make = seed.make
    vehicle.model = seed.model
    vehicle.year = seed.year
    vehicle.last_service_at = seed.last_service_at
    vehicle.next_service_due_at = seed.next_service_due_at
    return vehicle


async def seed_retell_mock_data() -> None:
    async with SessionLocal() as session:
        org = await get_default_organisation(session)
        await upsert_retell_phone(session, org)
        customer = await upsert_customer(session, org)
        await session.flush()

        for vehicle_seed in VEHICLE_PROFILES:
            await upsert_vehicle(session, org, customer, vehicle_seed)

        await session.commit()

        print("Seeded Retell mock data.")
        print(f"Organisation: {org.name} ({org.id})")
        print(f"Retell to_number: {RETELL_TO_NUMBER}")
        print(f"Caller from_number: {CALLER_FROM_NUMBER}")
        print(f"Customer ID: {customer.id}")
        print(f"Vehicles: {len(VEHICLE_PROFILES)}")


if __name__ == "__main__":
    asyncio.run(seed_retell_mock_data())
