"""Stock commands for the CLI: parse, call the domain, format."""

from __future__ import annotations

import argparse
from datetime import date

from rookery.render import emit_record, emit_records
from rookery.stock_batches import list_batches, receive_batch
from rookery.stock_items import STOCK_KINDS, STOCK_UNITS, create_stock_item, list_stock_items
from rookery.stock_movements import (
    MOVEMENT_KINDS,
    adjust_stock,
    issue_stock,
    list_movements,
    waste_stock,
)
from rookery.stock_reports import expiry_report, item_balances, low_stock, stock_valuation
from rookery.store import Store
from rookery.validation import parse_date


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    stock = commands.add_parser("stock", help="manage food and medicine stock")
    stock_commands = stock.add_subparsers(dest="stock_command", required=True)

    item = stock_commands.add_parser("item", help="manage stock items")
    item_commands = item.add_subparsers(dest="item_command", required=True)
    item_add = item_commands.add_parser("add", help="add a stock item")
    item_add.add_argument("--actor", required=True)
    item_add.add_argument("--name", required=True)
    item_add.add_argument("--kind", required=True, choices=STOCK_KINDS)
    item_add.add_argument("--unit", required=True, choices=STOCK_UNITS)
    item_add.add_argument("--reorder-threshold-milli", type=int, default=0)
    item_list = item_commands.add_parser("list", help="list stock items")
    item_list.add_argument("--kind", choices=STOCK_KINDS, default=None)

    batch = stock_commands.add_parser("batch", help="manage stock batches")
    batch_commands = batch.add_subparsers(dest="batch_command", required=True)
    receive = batch_commands.add_parser("receive", help="receive a dated lot")
    receive.add_argument("--actor", required=True)
    receive.add_argument("--item", required=True)
    receive.add_argument("--lot-code", required=True)
    receive.add_argument("--quantity-milli", required=True, type=int)
    receive.add_argument("--received-on", required=True, help="YYYY-MM-DD")
    receive.add_argument("--expiry-on", required=True, help="YYYY-MM-DD")
    receive.add_argument("--unit-cost-cents", required=True, type=int)
    receive.add_argument("--supplier", default="")
    batch_list = batch_commands.add_parser("list", help="list batches, soonest expiry first")
    batch_list.add_argument("--item", default=None)

    issue = stock_commands.add_parser("issue", help="issue stock FEFO, never partial")
    issue.add_argument("--actor", required=True)
    issue.add_argument("--item", required=True)
    issue.add_argument("--quantity-milli", required=True, type=int)
    issue.add_argument("--on", required=True, help="issue date YYYY-MM-DD")
    issue.add_argument("--patient", default=None)
    issue.add_argument("--reason", default="")
    waste = stock_commands.add_parser("waste", help="dispose of batch stock with a reason")
    waste.add_argument("batch_id", type=int)
    waste.add_argument("--actor", required=True)
    waste.add_argument("--quantity-milli", required=True, type=int)
    waste.add_argument("--reason", required=True)
    waste.add_argument("--on", required=True, help="waste date YYYY-MM-DD")
    adjust = stock_commands.add_parser("adjust", help="correct a batch balance by a signed delta")
    adjust.add_argument("batch_id", type=int)
    adjust.add_argument("--actor", required=True)
    adjust.add_argument("--delta-milli", required=True, type=int)
    adjust.add_argument("--reason", required=True)
    adjust.add_argument("--on", required=True, help="adjustment date YYYY-MM-DD")
    movements = stock_commands.add_parser("movements", help="list append-only stock movements")
    movements.add_argument("--item", default=None)
    movements.add_argument("--batch-id", type=int, default=None)
    movements.add_argument("--kind", choices=MOVEMENT_KINDS, default=None)
    movements.add_argument("--limit", type=int, default=100)
    for name, help_text in (
        ("balance", "balance per item, usable vs expired"),
        ("low", "items at or below their reorder threshold"),
        ("value", "stock value in cents, usable vs expired"),
    ):
        report = stock_commands.add_parser(name, help=help_text)
        report.add_argument("--as-of", default=None, help="YYYY-MM-DD; default today")
    expiry = stock_commands.add_parser("expiry", help="expired and expiring batches")
    expiry.add_argument("--as-of", default=None, help="YYYY-MM-DD; default today")
    expiry.add_argument("--within-days", type=int, default=30)


def run(store: Store, args: argparse.Namespace) -> int:
    if args.stock_command == "item":
        if args.item_command == "add":
            item = create_stock_item(
                store,
                actor=args.actor,
                name=args.name,
                kind=args.kind,
                unit=args.unit,
                reorder_threshold_milli=args.reorder_threshold_milli,
            )
            return emit_record(
                item, as_json=args.json, text=f"added stock item {item.slug} ({item.name})"
            )
        return emit_records(
            list_stock_items(store, kind=args.kind),
            as_json=args.json,
            columns=["slug", "name", "kind", "unit", "reorder_threshold_milli"],
            empty_text="no stock items yet",
        )
    if args.stock_command == "issue":
        result = issue_stock(
            store,
            actor=args.actor,
            item_slug=args.item,
            quantity_milli=args.quantity_milli,
            occurred_on=parse_date(args.on, field="on"),
            patient_code=args.patient,
            reason=args.reason,
        )
        lots = ", ".join(f"{a.lot_code}:{a.quantity_milli}" for a in result.allocations)
        text = f"issued {result.quantity_milli} milli-units of {result.item_slug} ({lots})"
        return emit_record(result, as_json=args.json, text=text)
    if args.stock_command in ("waste", "adjust"):
        on = parse_date(args.on, field="on")
        if args.stock_command == "waste":
            movement = waste_stock(
                store,
                actor=args.actor,
                batch_id=args.batch_id,
                quantity_milli=args.quantity_milli,
                reason=args.reason,
                occurred_on=on,
            )
        else:
            movement = adjust_stock(
                store,
                actor=args.actor,
                batch_id=args.batch_id,
                delta_milli=args.delta_milli,
                reason=args.reason,
                occurred_on=on,
            )
        text = f"{movement.kind} {movement.delta_milli} milli-units on lot {movement.lot_code}"
        return emit_record(movement, as_json=args.json, text=text)
    if args.stock_command == "movements":
        return emit_records(
            list_movements(
                store, item_slug=args.item, batch_id=args.batch_id, kind=args.kind, limit=args.limit
            ),
            as_json=args.json,
            columns=["id", "item_slug", "lot_code", "kind", "delta_milli", "occurred_on"],
            empty_text="no stock movements yet",
        )
    if args.stock_command in ("balance", "low", "expiry", "value"):
        as_of = parse_date(args.as_of, field="as_of") if args.as_of else date.today()
        if args.stock_command == "value":
            value = stock_valuation(store, as_of=as_of)
            text = (
                f"usable {value.usable_value_cents} cents, expired"
                f" {value.expired_value_cents} cents, total {value.total_value_cents} cents"
            )
            emit_record(value, as_json=args.json, text=text)
            return 0 if value.items else 1
        if args.stock_command == "expiry":
            code = emit_records(
                expiry_report(store, as_of=as_of, within_days=args.within_days),
                as_json=args.json,
                columns=["item_slug", "lot_code", "balance_milli", "expiry_on", "status"],
                empty_text="nothing expired or expiring soon",
            )
            return 1 - code  # findings are the negative answer
        rows = (
            item_balances(store, as_of=as_of)
            if args.stock_command == "balance"
            else low_stock(store, as_of=as_of)
        )
        code = emit_records(
            rows,
            as_json=args.json,
            columns=[
                "item_slug",
                "unit",
                "usable_milli",
                "expired_milli",
                "reorder_threshold_milli",
            ],
            empty_text="no stock items yet"
            if args.stock_command == "balance"
            else "nothing below its reorder threshold",
        )
        return code if args.stock_command == "balance" else 1 - code
    if args.batch_command == "receive":
        batch = receive_batch(
            store,
            actor=args.actor,
            item_slug=args.item,
            lot_code=args.lot_code,
            quantity_milli=args.quantity_milli,
            received_on=parse_date(args.received_on, field="received_on"),
            expiry_on=parse_date(args.expiry_on, field="expiry_on"),
            unit_cost_cents=args.unit_cost_cents,
            supplier=args.supplier,
        )
        return emit_record(
            batch,
            as_json=args.json,
            text=f"received lot {batch.lot_code} of {batch.item_slug}: {batch.balance_milli}",
        )
    return emit_records(
        list_batches(store, item_slug=args.item),
        as_json=args.json,
        columns=["id", "item_slug", "lot_code", "balance_milli", "expiry_on"],
        empty_text="no stock batches yet",
    )
