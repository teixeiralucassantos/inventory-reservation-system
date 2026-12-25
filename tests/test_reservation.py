import pytest

from inventory_reservation.reservation import (
    InventoryReservationSystem,
    InsufficientStockError,
    ReservationNotFoundError,
    ReservationExpiredError,
    ProductNotFoundError,
)


def make_clock(start=1000.0):
    state = {"now": start}

    def clock():
        return state["now"]

    def advance(seconds):
        state["now"] += seconds

    return clock, advance


def test_reserve_reduces_available_stock():
    clock, _ = make_clock()
    system = InventoryReservationSystem(clock=clock)
    system.add_product("camiseta-m", total_stock=10)
    system.reserve("camiseta-m", quantity=3, ttl_seconds=600)
    assert system.available_stock("camiseta-m") == 7


def test_reserve_more_than_available_raises():
    clock, _ = make_clock()
    system = InventoryReservationSystem(clock=clock)
    system.add_product("camiseta-m", total_stock=5)
    with pytest.raises(InsufficientStockError):
        system.reserve("camiseta-m", quantity=6, ttl_seconds=600)


def test_confirm_deducts_from_permanent_stock():
    clock, _ = make_clock()
    system = InventoryReservationSystem(clock=clock)
    system.add_product("camiseta-m", total_stock=10)
    reservation_id = system.reserve("camiseta-m", quantity=3, ttl_seconds=600)
    system.confirm(reservation_id)

    assert system.sold_quantity("camiseta-m") == 3
    assert system.available_stock("camiseta-m") == 7  # permanece reduzido apos confirmacao


def test_cancel_releases_reserved_stock():
    clock, _ = make_clock()
    system = InventoryReservationSystem(clock=clock)
    system.add_product("camiseta-m", total_stock=10)
    reservation_id = system.reserve("camiseta-m", quantity=3, ttl_seconds=600)
    system.cancel(reservation_id)
    assert system.available_stock("camiseta-m") == 10


def test_expired_reservation_releases_stock_automatically():
    clock, advance = make_clock()
    system = InventoryReservationSystem(clock=clock)
    system.add_product("camiseta-m", total_stock=10)
    system.reserve("camiseta-m", quantity=3, ttl_seconds=60)

    advance(61)
    assert system.available_stock("camiseta-m") == 10


def test_confirming_expired_reservation_raises():
    clock, advance = make_clock()
    system = InventoryReservationSystem(clock=clock)
    system.add_product("camiseta-m", total_stock=10)
    reservation_id = system.reserve("camiseta-m", quantity=3, ttl_seconds=60)

    advance(61)
    with pytest.raises(ReservationExpiredError):
        system.confirm(reservation_id)


def test_confirming_unknown_reservation_raises():
    system = InventoryReservationSystem()
    with pytest.raises(ReservationNotFoundError):
        system.confirm("fantasma")


def test_cannot_oversell_with_concurrent_reservations():
    clock, _ = make_clock()
    system = InventoryReservationSystem(clock=clock)
    system.add_product("edicao-limitada", total_stock=1)

    system.reserve("edicao-limitada", quantity=1, ttl_seconds=600)
    with pytest.raises(InsufficientStockError):
        system.reserve("edicao-limitada", quantity=1, ttl_seconds=600)


def test_unknown_product_raises():
    system = InventoryReservationSystem()
    with pytest.raises(ProductNotFoundError):
        system.available_stock("inexistente")


def test_expired_reservation_frees_stock_for_new_reservation():
    clock, advance = make_clock()
    system = InventoryReservationSystem(clock=clock)
    system.add_product("edicao-limitada", total_stock=1)

    first = system.reserve("edicao-limitada", quantity=1, ttl_seconds=60)
    advance(61)

    second = system.reserve("edicao-limitada", quantity=1, ttl_seconds=60)
    assert second != first


def test_confirming_twice_does_not_double_deduct():
    clock, _ = make_clock()
    system = InventoryReservationSystem(clock=clock)
    system.add_product("camiseta-m", total_stock=10)
    reservation_id = system.reserve("camiseta-m", quantity=3, ttl_seconds=600)
    system.confirm(reservation_id)
    system.confirm(reservation_id)  # chamada idempotente
    assert system.sold_quantity("camiseta-m") == 3
