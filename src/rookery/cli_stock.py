"""Stock commands for the CLI: parse, call the domain, format."""

from __future__ import annotations

import argparse

from rookery.render import emit_record, emit_records
from rookery.stock_batches import list_batches, receive_batch
from rookery.stock_items import STOCK_KINDS, STOCK_UNITS, create_stock_item, list_stock_items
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
