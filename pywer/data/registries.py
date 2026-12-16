# ---------------------------------------------------------------- static registry blobs
"""Bundled static registry payloads PocketMine always sends at login.

A Bedrock client builds its biome and actor-identifier registries from the
``BiomeDefinitionList`` and ``AvailableActorIdentifiers`` packets. PocketMine always
sends both, so a client that never receives them has an empty registry - which makes
it fail (out-of-range) the moment it looks a biome or actor identifier up, e.g. while
opening the pause menu. The payloads are raw network-NBT compound blobs.
"""

from pathlib import Path

_DATA_DIR = Path(__file__).resolve().parent


def _load(name):
    path = _DATA_DIR / name
    try:
        return path.read_bytes()
    except OSError:
        return b""


# BiomeDefinitionListPacket (id 122) payload.
BIOME_DEFINITIONS = _load("biome_definitions.nbt")
# AvailableActorIdentifiersPacket (id 119) payload.
ENTITY_IDENTIFIERS = _load("entity_identifiers.nbt")
# AvailableCommandsPacket (id 76) payload - the vanilla command list, as PocketMine sends it.
AVAILABLE_COMMANDS = _load("available_commands.bin")
# CraftingDataPacket (id 52) payload - the full recipe list (empty data crashes the client's
# recipe book / UI, which reads it with std::vector::at).
CRAFTING_DATA = _load("crafting_data.bin")
# CreativeContentPacket (id 145) payload - the creative item list (same reason).
CREATIVE_CONTENT = _load("creative_content.bin")


def _parse_creative_content(data):
    """Parse the CreativeContent payload into {creativeNetId: (id, count, meta, nbt)}.

    The client's CreativeCreate action carries only the creative net id, so the server
    must map it back to the real item to actually give the right thing.
    """
    import struct

    def uv(buf, o):
        v = 0
        s = 0
        while True:
            x = buf[o]
            o += 1
            v |= (x & 0x7F) << s
            if not (x & 0x80):
                return v, o
            s += 7

    def svar(buf, o):
        v, o = uv(buf, o)
        return (v >> 1) ^ -(v & 1), o

    if not data:
        return {}
    out = {}
    o = 0
    try:
        n, o = uv(data, 0)
        for _ in range(n):
            netid, o = uv(data, o)
            iid, o = uv(data, o)
            if iid != 0:
                count = struct.unpack_from("<H", data, o)[0]
                o += 2
                meta, o = uv(data, o)
                _, o = svar(data, o)  # block runtime id
                ln, o = uv(data, o)
                extra = data[o:o + ln]
                o += ln
            else:
                count, meta, extra = 0, 0, b""
            out[netid] = (iid, max(1, count), meta, extra)
    except (IndexError, struct.error):
        pass
    return out


CREATIVE_ITEMS = _parse_creative_content(CREATIVE_CONTENT)
