from sqlalchemy.ext.asyncio import AsyncSession
from datetime import date, datetime, timedelta, timezone
from sqlalchemy import select, or_
from sqlalchemy.orm import selectinload
from fastapi import HTTPException, status
from app.models.fine import Fine
from app.models.rental import Rental


async def get_my_fines(
    db: AsyncSession,
    borrower_id: str
) -> list:
    await calculate_overdue_fines(db, borrower_id)
    result = await db.execute(
        select(Fine)
        .options(
            selectinload(Fine.rental).selectinload(Rental.listing),  # ✅ nested load
            selectinload(Fine.borrower),
        )
        .where(Fine.borrower_id == borrower_id)
    )
    return result.scalars().all()


async def get_fine_by_id(
    db: AsyncSession,
    fine_id: str
) -> Fine:
    result = await db.execute(
        select(Fine)
        .options(
            selectinload(Fine.rental),
            selectinload(Fine.borrower),
        )
        .where(Fine.id == fine_id)
    )
    fine = result.scalar_one_or_none()

    if not fine:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Fine not found",
        )
    return fine


async def pay_fine(
    db: AsyncSession,
    fine_id: str,
    lister_id: str
) -> Fine:
    fine = await get_fine_by_id(db, fine_id)

    # Get the rental to verify the lister
    rental_result = await db.execute(
        select(Rental).where(Rental.id == fine.rental_id)
    )
    rental = rental_result.scalar_one_or_none()

    if not rental:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Associated rental not found",
        )

    # Only lister can confirm fine is paid
    if rental.lister_id != lister_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the lister can mark a fine as paid",
        )

    if fine.status == "paid":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This fine has already been paid",
        )

    if rental.status != "returned":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mark the equipment as returned first",
        )

    fine.status = "paid"
    db.add(fine)
    await db.flush()
    return await get_fine_by_id(db, fine_id)


async def get_lister_fines(
    db: AsyncSession,
    lister_id: str
) -> list:
    await calculate_overdue_fines(db, lister_id)
    result = await db.execute(
        select(Fine)
        .options(
            selectinload(Fine.rental),
            selectinload(Fine.borrower),
        )
        .join(Rental, Fine.rental_id == Rental.id)
        .where(Rental.lister_id == lister_id)
    )
    return result.scalars().all()


async def get_all_fines(db: AsyncSession) -> list:
    result = await db.execute(
        select(Fine)
        .options(
            selectinload(Fine.rental).selectinload(Rental.listing),
            selectinload(Fine.borrower),
        )
    )
    return result.scalars().all()


IST = timezone(timedelta(hours=5, minutes=30))


def today_ist() -> date:
    return datetime.now(IST).date()


async def sync_fine(db: AsyncSession, rental: Rental, daily_rate, today: date) -> Fine | None:
    """Keep one unpaid fine per late rental, with an up to date amount."""
    days = (today - rental.due_date).days
    if days <= 0:
        return None

    result = await db.execute(select(Fine).where(Fine.rental_id == rental.id))
    fine = result.scalars().first()
    if fine and fine.status == "paid":
        return fine
    if not fine:
        fine = Fine(borrower_id=rental.borrower_id, status="unpaid")
        rental.fine = fine

    fine.days_overdue = days
    fine.amount = days * float(daily_rate) * rental.quantity
    db.add(fine)
    return fine


async def calculate_overdue_fines(db: AsyncSession, user_id: str | None = None) -> int:
    """Run on dashboard load, so no background worker is needed."""
    today = today_ist()
    query = (
        select(Rental)
        .options(selectinload(Rental.listing), selectinload(Rental.fine))
        .where(Rental.status.in_(["active", "overdue"]), Rental.due_date < today)
        .with_for_update()  # stops parallel requests creating two fines
    )
    if user_id:
        query = query.where(or_(Rental.borrower_id == user_id, Rental.lister_id == user_id))

    created = 0
    for rental in (await db.execute(query)).scalars().all():
        had_fine = rental.fine is not None
        await sync_fine(db, rental, rental.listing.daily_rate, today)
        rental.status = "overdue"
        created += not had_fine

    await db.flush()
    return created
