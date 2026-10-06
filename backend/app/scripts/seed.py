"""Seed the database with a demo tenant.

Uses "Steady Manor" as the demo tenant name — never seed with the user's real name.

Usage (from repo root):
    docker compose exec backend python -m app.scripts.seed
"""

import asyncio
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionLocal
from app.logging_config import configure_logging, get_logger

DEFAULT_SCORING_WEIGHTS = {
    "budget": 0.30,
    "room_type": 0.20,
    "facilities": 0.20,
    "location": 0.15,
    "availability": 0.10,
    "lifestyle": 0.05,
}

GLOBAL_FACILITIES = [
    ("wifi", "Wi-Fi", "basics"),
    ("parking", "Parking", "basics"),
    ("laundry", "Laundry room", "basics"),
    ("bike_storage", "Bike storage", "basics"),
    ("cleaning", "Weekly cleaning", "basics"),
    ("bills_included", "Bills included", "basics"),
    ("cctv", "24/7 CCTV", "basics"),
    ("keycard_access", "Keycard access", "basics"),
    ("en_suite", "En-suite bathroom", "basics"),
    ("shared_bathroom", "Shared bathroom", "basics"),
    ("study_desk", "Study desk", "study"),
    ("study_area", "Communal study area", "study"),
    ("silent_floor", "Silent floor", "study"),
    ("printing", "Printing / scanning", "study"),
    ("high_speed_wifi", "High-speed Wi-Fi", "study"),
    ("bookable_pods", "Bookable study pods", "study"),
    ("library", "On-site library", "study"),
    ("gym", "Gym", "wellness"),
    ("yoga_studio", "Yoga studio", "wellness"),
    ("sauna", "Sauna", "wellness"),
    ("outdoor_space", "Garden / outdoor space", "wellness"),
    ("courtyard", "Courtyard", "wellness"),
    ("terrace", "Rooftop terrace", "wellness"),
    ("cinema", "Cinema room", "social"),
    ("games_room", "Games room", "social"),
    ("pool_table", "Pool table", "social"),
    ("dining", "Communal dining", "social"),
    ("kitchen_shared", "Shared kitchen", "social"),
    ("kitchen_private", "Private kitchen", "social"),
    ("cafe", "Café on-site", "social"),
    ("events", "Resident events", "social"),
    ("common_room", "Common room", "social"),
    ("pet_friendly", "Pet friendly", "basics"),
    ("wheelchair_accessible", "Step-free access", "basics"),
    ("balcony", "Balcony", "basics"),
    ("air_conditioning", "Air conditioning", "basics"),
    ("heating_included", "Heating included", "basics"),
    ("smart_tv", "Smart TV", "basics"),
    ("all_female", "Female-only floor", "basics"),
    ("postal_service", "Postal service / parcel room", "basics"),
]


async def _bypass_rls(session: AsyncSession) -> None:
    """Session is a superuser via the postgres container's `concierge` role.
    That role is the table owner, but FORCE RLS still applies.
    Setting the tenant context per insert is how the seed script satisfies the policy.
    """
    # No-op placeholder: we set app.current_tenant_id per section below.
    pass


async def _set_tenant(session: AsyncSession, tenant_id: UUID) -> None:
    await session.execute(
        text("SELECT set_config('app.current_tenant_id', :setting_value, true)"),
        {"setting_value": str(tenant_id)},
    )


async def _clear_tenant(session: AsyncSession) -> None:
    # No-op — a fresh session starts with app.current_tenant_id unset, and calling
    # RESET on it can leave an empty string that the RLS policy would then choke on
    # (unless NULLIF-wrapped, which we do — but staying explicit here is safer).
    return


async def seed() -> None:
    configure_logging()
    log = get_logger("seed")

    async with AsyncSessionLocal() as session:
        # ─── Global facility catalog (tenant_id IS NULL, so RLS lets us insert freely)
        await _clear_tenant(session)
        existing = (
            await session.execute(text("SELECT COUNT(*) FROM facilities WHERE tenant_id IS NULL"))
        ).scalar_one()
        if existing == 0:
            await session.execute(
                text("""
                    INSERT INTO facilities (key, label, category)
                    VALUES (:key, :label, :category)
                """),
                [{"key": k, "label": lbl, "category": cat} for (k, lbl, cat) in GLOBAL_FACILITIES],
            )
            log.info("seeded.facilities", count=len(GLOBAL_FACILITIES))
        else:
            log.info("skip.facilities", existing=existing)

        # ─── Demo tenant: Steady Manor
        existing_tenant = (
            await session.execute(text("SELECT id FROM tenants WHERE slug = 'steady-manor'"))
        ).scalar_one_or_none()

        if existing_tenant is not None:
            log.info("skip.tenant", slug="steady-manor")
            await session.commit()
            return

        tenant_id = uuid4()
        owner_id = uuid4()

        await session.execute(
            text("""
                INSERT INTO tenants (id, slug, name, plan, settings)
                VALUES (:id, 'steady-manor', 'Steady Manor', 'trial',
                        '{"timezone":"Europe/London","currency":"GBP"}')
            """),
            {"id": tenant_id},
        )
        log.info("seeded.tenant", id=str(tenant_id))

        await session.execute(
            text("""
                INSERT INTO users (id, email, full_name)
                VALUES (:id, 'owner@steady-manor.demo', 'Steady Manny')
            """),
            {"id": owner_id},
        )
        await session.execute(
            text("""
                INSERT INTO users_tenants (user_id, tenant_id, role)
                VALUES (:uid, :tid, 'owner')
            """),
            {"uid": owner_id, "tid": tenant_id},
        )

        # Everything below is tenant-scoped: enable RLS context.
        await _set_tenant(session, tenant_id)

        await session.execute(
            text("""
                INSERT INTO tenant_scoring_config (tenant_id, weights)
                VALUES (:tid, CAST(:w AS jsonb))
            """),
            {
                "tid": tenant_id,
                "w": '{"budget":0.30,"room_type":0.20,"facilities":0.20,"location":0.15,"availability":0.10,"lifestyle":0.05}',
            },
        )

        # ─── Two properties, six rooms each = twelve rooms
        properties = [
            {
                "id": uuid4(),
                "name": "Steady Manor Bradford",
                "city": "Bradford",
                "postcode": "BD7 1DP",
                "description": "Purpose-built student accommodation opposite the University of Bradford. "
                "Quiet study floors, on-site gym, and a resident-only cinema room.",
            },
            {
                "id": uuid4(),
                "name": "Steady Manor Leeds",
                "city": "Leeds",
                "postcode": "LS2 9JT",
                "description": "Modern student residence in central Leeds. Rooftop terrace, gym, "
                "high-speed Wi-Fi, and 24/7 keycard access.",
            },
        ]

        for prop in properties:
            await session.execute(
                text("""
                    INSERT INTO properties (id, tenant_id, name, type, city, postcode, country,
                                            description, metadata)
                    VALUES (:id, :tid, :name, 'student', :city, :postcode, 'GB',
                            :description, '{"phone":"+44 1274 000000"}')
                """),
                {"tid": tenant_id, **prop},
            )

        room_defs = [
            # (property_index, name, room_type, price, size, floor, facilities_keys)
            (
                0,
                "Bronze Studio A1",
                "studio",
                Decimal("179"),
                18.0,
                1,
                ["wifi", "en_suite", "study_desk", "cleaning", "bills_included", "kitchen_private"],
            ),
            (
                0,
                "Silver En-suite B4",
                "en_suite",
                Decimal("149"),
                14.5,
                2,
                ["wifi", "en_suite", "study_desk", "cleaning", "bills_included", "kitchen_shared"],
            ),
            (
                0,
                "Silent Floor Single C2",
                "single",
                Decimal("129"),
                11.0,
                3,
                ["wifi", "shared_bathroom", "study_desk", "silent_floor", "study_area", "cleaning"],
            ),
            (
                0,
                "Gold Studio D1",
                "studio",
                Decimal("219"),
                22.0,
                4,
                [
                    "wifi",
                    "high_speed_wifi",
                    "en_suite",
                    "study_desk",
                    "kitchen_private",
                    "balcony",
                    "cleaning",
                ],
            ),
            (
                0,
                "Accessible Studio E1",
                "studio",
                Decimal("189"),
                24.0,
                0,
                [
                    "wifi",
                    "en_suite",
                    "study_desk",
                    "wheelchair_accessible",
                    "kitchen_private",
                    "cleaning",
                ],
            ),
            (
                0,
                "Twin Share F2",
                "shared",
                Decimal("109"),
                16.0,
                2,
                ["wifi", "shared_bathroom", "study_desk", "kitchen_shared", "cleaning"],
            ),
            (
                1,
                "Rooftop Studio 12A",
                "studio",
                Decimal("239"),
                21.0,
                12,
                [
                    "wifi",
                    "high_speed_wifi",
                    "en_suite",
                    "study_desk",
                    "terrace",
                    "gym",
                    "cleaning",
                    "keycard_access",
                ],
            ),
            (
                1,
                "Deluxe En-suite 8C",
                "en_suite",
                Decimal("189"),
                15.0,
                8,
                [
                    "wifi",
                    "en_suite",
                    "study_desk",
                    "gym",
                    "cleaning",
                    "keycard_access",
                    "kitchen_shared",
                ],
            ),
            (
                1,
                "Standard En-suite 5B",
                "en_suite",
                Decimal("159"),
                13.5,
                5,
                ["wifi", "en_suite", "study_desk", "cleaning", "keycard_access", "kitchen_shared"],
            ),
            (
                1,
                "Silent Study Single 3D",
                "single",
                Decimal("139"),
                11.5,
                3,
                [
                    "wifi",
                    "shared_bathroom",
                    "study_desk",
                    "silent_floor",
                    "bookable_pods",
                    "cleaning",
                ],
            ),
            (
                1,
                "Two-Bed Flat 7",
                "2_bed",
                Decimal("299"),
                34.0,
                7,
                ["wifi", "en_suite", "kitchen_private", "cleaning", "keycard_access", "gym"],
            ),
            (
                1,
                "Ground Floor Studio 1B",
                "studio",
                Decimal("175"),
                19.0,
                0,
                [
                    "wifi",
                    "en_suite",
                    "study_desk",
                    "wheelchair_accessible",
                    "kitchen_private",
                    "cleaning",
                ],
            ),
        ]

        today = date.today()
        for prop_idx, name, rtype, price, sqm, floor, fac_keys in room_defs:
            room_id = uuid4()
            await session.execute(
                text("""
                    INSERT INTO rooms (id, tenant_id, property_id, name, room_type,
                                       price_amount, price_currency, price_period,
                                       available_from, available_until, is_available,
                                       size_sqm, floor, description)
                    VALUES (:id, :tid, :pid, :name, :rtype,
                            :price, 'GBP', 'week',
                            :from_, :until, true,
                            :sqm, :floor, :desc)
                """),
                {
                    "id": room_id,
                    "tid": tenant_id,
                    "pid": properties[prop_idx]["id"],
                    "name": name,
                    "rtype": rtype,
                    "price": price,
                    "from_": today,
                    "until": today + timedelta(days=365),
                    "sqm": sqm,
                    "floor": floor,
                    "desc": f"{name} at {properties[prop_idx]['name']}.",
                },
            )

            # Link facilities. Global catalog rows have tenant_id IS NULL.
            for key in fac_keys:
                await session.execute(
                    text("""
                        INSERT INTO room_facilities (room_id, facility_id, tenant_id)
                        SELECT :rid, id, :tid
                        FROM facilities WHERE key = :k AND tenant_id IS NULL
                    """),
                    {"rid": room_id, "tid": tenant_id, "k": key},
                )

        log.info("seeded.properties", count=len(properties))
        log.info("seeded.rooms", count=len(room_defs))

        # ─── One demo document (metadata only; embeddings come in Phase 6)
        doc_id = uuid4()
        await session.execute(
            text("""
                INSERT INTO documents (id, tenant_id, title, source_url, mime_type,
                                       byte_size, status, uploaded_by, metadata)
                VALUES (:id, :tid, 'Steady Manor — House Rules 2026',
                        'https://example.r2.dev/steady-manor/house-rules-2026.pdf',
                        'application/pdf', 245678, 'ready', :uid,
                        CAST(:meta AS jsonb))
            """),
            {
                "id": doc_id,
                "tid": tenant_id,
                "uid": owner_id,
                "meta": '{"pages":18,"version":"2026-a"}',
            },
        )
        log.info("seeded.document", id=str(doc_id))

        await session.commit()
        log.info("seed.complete", tenant="steady-manor")


if __name__ == "__main__":
    asyncio.run(seed())
