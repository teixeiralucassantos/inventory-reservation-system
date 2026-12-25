# Inventory Reservation System

Sistema de reserva de estoque com expiracao automatica (TTL), usado para
o fluxo classico de checkout de e-commerce, prevenindo overselling mesmo
sob checkouts concorrentes disputando o mesmo item.

## Funcionalidades

- `add_product(id, total_stock)`: registra um produto com estoque total.
- `reserve(id, quantidade, ttl_seconds)`: reserva temporariamente uma
  quantidade, retornando um id de reserva; levanta `InsufficientStockError`
  se nao houver estoque disponivel suficiente.
- `confirm(reservation_id)`: converte a reserva em venda definitiva
  (debita do estoque permanente); idempotente — confirmar duas vezes nao
  debita duas vezes.
- `cancel(reservation_id)`: libera a reserva explicitamente (ex: usuario
  abandonou o checkout).
- `available_stock(id)`: calcula o estoque disponivel para novas reservas
  como `total - vendido - reservas ativas (nao expiradas)`.
- Reservas expiradas (TTL vencido) liberam a quantidade automaticamente,
  sem necessidade de uma rotina de limpeza separada.

## Problema resolvido

Em checkouts de e-commerce, e comum reservar o item no carrinho por um
tempo limitado (ex: 10 minutos) enquanto o cliente finaliza o pagamento,
para evitar que o mesmo item seja vendido duas vezes a clientes diferentes
que o adicionaram ao carrinho quase simultaneamente. Mas a reserva nao
pode durar para sempre: se o cliente abandonar o checkout, o item deve
voltar a ficar disponivel apos um tempo. Este sistema resolve ambos os
lados: `available_stock` sempre subtrai reservas ainda validas do estoque
total, entao um segundo cliente nunca consegue reservar mais do que
realmente sobra; e reservas expiradas deixam de contar automaticamente
(sem exigir que algum worker as limpe explicitamente), porque o calculo
de disponibilidade verifica `expires_at` a cada chamada.

## Arquitetura

- `src/inventory_reservation/reservation.py` —
  `InventoryReservationSystem`: mantem o estoque total, o vendido, e os
  "holds" (reservas) ativos; relogio injetavel para testes deterministicos
  de expiracao.

## Instalacao

```powershell
pip install -r requirements.txt
```

## Uso

```python
from inventory_reservation.reservation import InventoryReservationSystem

system = InventoryReservationSystem()
system.add_product("tenis-42", total_stock=5)

reservation_id = system.reserve("tenis-42", quantity=1, ttl_seconds=600)
# ... cliente finaliza o pagamento ...
system.confirm(reservation_id)
```

## Testes

```powershell
pytest -v
```

11 testes cobrindo reserva, confirmacao, cancelamento, expiracao
automatica, prevencao de overselling em reservas concorrentes e
idempotencia da confirmacao.

## Limitacoes conhecidas

- Em memoria, de processo unico; um sistema de e-commerce real
  distribuiria isso entre multiplas instancias usando um backend
  compartilhado (ex: Redis com `SETNX`/locks, ou uma transacao de banco
  com `SELECT FOR UPDATE`).
- Nao remove reservas expiradas da memoria automaticamente (elas apenas
  deixam de contar no calculo de disponibilidade); um processo real
  periodicamente faria limpeza para controlar o uso de memoria.

## Licenca

MIT
