"""Regression tests for block/item registration.

The network block runtime id must be the index of the block state in the
client's canonical 1.21.50 palette, not an FNV state hash. These ids were
extracted from PocketMine-MP's ``canonical_block_states-1.21.50.nbt``.
"""

import unittest

from pywer import config
from pywer.data.item_table import ITEM_TABLE, item_runtime_id
from pywer.util.serializer import ByteReader
from pywer.world.blocks import (
    BLOCK_RUNTIME,
    CANONICAL_RUNTIME,
    RUNTIME_TO_KEY,
    block_key_from_runtime,
    item_key_for_id,
)
from pywer.world.chunk import build_update_block

# Canonical network runtime ids for protocol 766 (verified against the 1.21.50 data).
EXPECTED = {
    "air": 11996,
    "stone": 2403,
    "grass_block": 10539,
    "dirt": 9362,
    "coarse_dirt": 6304,
    "sand": 5895,
    "gravel": 15123,
    "cobblestone": 4904,
    "oak_planks": 13758,
    "sandstone": 4953,
    "bedrock": 12537,
    "water": 8785,
    "oak_log": 1254,
    "oak_leaves": 2623,
    "crafting_table": 10023,
    "chest": 12695,
    "furnace": 14121,
    "lit_furnace": 13245,
    "blast_furnace": 13782,
    "smoker": 2398,
    "tnt": 12014,
    "enchanting_table": 12058,
    "brewing_stand": 13766,
    "stonecutter_block": 13789,
    "anvil": 11963,
    "gold_block": 1305,
}


class TestBlockRuntimeIds(unittest.TestCase):
    def test_every_canonical_id_matches_the_reference(self):
        self.assertEqual(CANONICAL_RUNTIME, EXPECTED)

    def test_registered_blocks_use_the_canonical_id(self):
        for key, rid in EXPECTED.items():
            with self.subTest(key=key):
                self.assertEqual(BLOCK_RUNTIME[key], rid)

    def test_ids_are_small_palette_indices_not_hashes(self):
        # A hash is a full 32-bit value; a palette index is < 15162.
        for key, rid in BLOCK_RUNTIME.items():
            with self.subTest(key=key):
                self.assertGreaterEqual(rid, 0)
                self.assertLess(rid, 15162)

    def test_reverse_lookup_resolves_the_runtime_id(self):
        for key, rid in EXPECTED.items():
            with self.subTest(key=key):
                self.assertEqual(block_key_from_runtime(rid), key)

    def test_update_block_writes_the_canonical_id(self):
        body = build_update_block(0, 64, 0, "stone")
        r = ByteReader(body)
        self.assertEqual(r.read_varint32(), 0)
        self.assertEqual(r.read_varuint32(), 64)
        self.assertEqual(r.read_varint32(), 0)
        self.assertEqual(r.read_varuint32(), EXPECTED["stone"])

    def test_no_block_uses_a_fnv_hash(self):
        # The old bug: a registered block's id was a 32-bit hash. None of the
        # shipped blocks may look like one.
        self.assertNotIn(BLOCK_RUNTIME["stone"], (-2144268767,))
        self.assertEqual(block_key_from_runtime(BLOCK_RUNTIME["stone"]), "stone")
        self.assertEqual(RUNTIME_TO_KEY[EXPECTED["air"]], "air")

    def test_chest_uses_cardinal_direction(self):
        from pywer.world.blocks import BLOCK_DEFS

        _identifier, states = BLOCK_DEFS["chest"]
        self.assertIn("minecraft:cardinal_direction", states)
        self.assertNotIn("facing_direction", states)


class TestStartGameHashFlag(unittest.TestCase):
    def test_hashes_flag_is_disabled(self):
        # Pywer sends canonical indices, so the client must be told they are not
        # hashes or nothing renders.
        self.assertFalse(config.USE_BLOCK_HASHES)


class TestItemRegistration(unittest.TestCase):
    def test_item_table_size(self):
        self.assertEqual(len(ITEM_TABLE), 1789)

    def test_known_item_ids(self):
        self.assertEqual(item_runtime_id("stone"), 1)
        self.assertEqual(item_runtime_id("oak_log"), 17)
        self.assertEqual(item_runtime_id("diamond_pickaxe"), 342)

    def test_item_reverse_lookup(self):
        self.assertEqual(item_key_for_id(item_runtime_id("stone")), "stone")


if __name__ == "__main__":
    unittest.main()
