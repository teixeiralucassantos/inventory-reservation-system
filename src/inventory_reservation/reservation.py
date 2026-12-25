import time
import uuid
from dataclasses import dataclass, field
from typing import Callable, Dict


class InsufficientStockError(Exception):
    pass


class ReservationNotFoundError(Exception):
    pass


class ReservationExpiredError(Exception):
    pass


class ProductNotFoundError(Exception):
    pass


@dataclass
class _Hold:
    reservation_id: str
    product_id: str
    quantity: int
    expires_at: float
    confirmed: bool = False


class InventoryReservationSystem:
    """Sistema de reserva de estoque com expiracao automatica (TTL),
    usado para o fluxo classico de checkout de e-commerce: ao adicionar
    um item ao carrinho/iniciar o checkout, uma quantidade e reservada
    temporariamente (nao disponivel para outros compradores), mas so e
    de fato debitada do estoque permanente quando o pagamento e
    confirmado. Se o checkout nao for concluido a tempo, a reserva expira
    e a quantidade volta a ficar disponivel.

    O estoque disponivel para novas reservas e sempre
    `total - vendido - soma das reservas ativas (nao expiradas)`, o que
    impede overselling mesmo com multiplos checkouts concorrentes
    disputando o mesmo item.
    """

    def __init__(self, clock: Callable[[], float] = None):
        self._clock = clock or time.time
        self._total_stock: Dict[str, int] = {}
        self._sold: Dict[str, int] = {}
        self._holds: Dict[str, _Hold] = {}

    def add_product(self, product_id: str, total_stock: int) -> None:
        self._total_stock[product_id] = total_stock
        self._sold.setdefault(product_id, 0)

    def _require_product(self, product_id: str) -> None:
        if product_id not in self._total_stock:
            raise ProductNotFoundError(f"produto desconhecido: '{product_id}'")

    def _active_reserved(self, product_id: str) -> int:
        now = self._clock()
        return sum(
            h.quantity
            for h in self._holds.values()
            if h.product_id == product_id and not h.confirmed and h.expires_at > now
        )

    def available_stock(self, product_id: str) -> int:
        self._require_product(product_id)
        return self._total_stock[product_id] - self._sold[product_id] - self._active_reserved(product_id)

    def reserve(self, product_id: str, quantity: int, ttl_seconds: float) -> str:
        self._require_product(product_id)
        if quantity > self.available_stock(product_id):
            raise InsufficientStockError(
                f"estoque insuficiente para '{product_id}': disponivel {self.available_stock(product_id)}, pedido {quantity}"
            )
        reservation_id = str(uuid.uuid4())
        self._holds[reservation_id] = _Hold(
            reservation_id=reservation_id,
            product_id=product_id,
            quantity=quantity,
            expires_at=self._clock() + ttl_seconds,
        )
        return reservation_id

    def _require_active_hold(self, reservation_id: str) -> _Hold:
        hold = self._holds.get(reservation_id)
        if hold is None:
            raise ReservationNotFoundError(f"reserva desconhecida: '{reservation_id}'")
        if hold.confirmed:
            return hold
        if hold.expires_at <= self._clock():
            raise ReservationExpiredError(f"reserva '{reservation_id}' ja expirou")
        return hold

    def confirm(self, reservation_id: str) -> None:
        hold = self._require_active_hold(reservation_id)
        if hold.confirmed:
            return
        self._sold[hold.product_id] += hold.quantity
        hold.confirmed = True

    def cancel(self, reservation_id: str) -> None:
        hold = self._holds.get(reservation_id)
        if hold is None:
            raise ReservationNotFoundError(f"reserva desconhecida: '{reservation_id}'")
        del self._holds[reservation_id]

    def sold_quantity(self, product_id: str) -> int:
        self._require_product(product_id)
        return self._sold[product_id]
