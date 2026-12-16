# ---------------------------------------------------------------- player skin / PlayerList packets
"""Player skin data decoder and serializer for PlayerSkinPacket / PlayerListPacket."""

import base64
import json
import uuid
from .. import config
from ..util.serializer import ByteWriter
from ..log import log


def _b64(v):
    try:
        v = str(v or "")
        return base64.b64decode(v + "=" * (-len(v) % 4))
    except Exception:
        return b""


def _img(w, h, data):
    return ByteWriter().write_i32(int(w)).write_i32(int(h)).write_string(data).get()


def build_skin(cd):
    """SkinData wire format (PacketSerializer::putSkin, 1.21.50) built from the clientData JWT.

    Match PocketMine-MP 5.24's LegacySkinAdapter: parse the geometry name from the
    resource patch, preserve geometry/cape data, and strip persona pieces and animations.
    In this protocol version an empty geometry-data string stays empty.
    """
    sd = _b64(cd.get("SkinData"))
    try:
        sw = int(cd.get("SkinImageWidth", 0) or 0)
        sh = int(cd.get("SkinImageHeight", 0) or 0)
    except (TypeError, ValueError):
        sw = sh = 0
    if not sd or sw * sh * 4 != len(sd) or (sw, sh) not in ((64, 64), (64, 32), (128, 128)):
        sd = b"\x80\x80\x80\xff" * (64 * 64)
        sw = sh = 64
    skin_id = str(cd.get("SkinId", "") or "")
    if not skin_id:
        skin_id = "Standard_Custom"
    persona = bool(cd.get("PersonaSkin", False))
    if persona:
        # PocketMine 5.24's LegacySkinAdapter replaces persona skins with a safe
        # classic 64x64 skin before sending them to clients.
        sd = uuid.uuid4().bytes[:3] + b"\xff"
        sd *= 64 * 64
        sw = sh = 64
        skin_id = "Standard_Custom"

    geometry_name = "geometry.humanoid.custom"
    resource_patch = _b64(cd.get("SkinResourcePatch"))
    try:
        patch_data = json.loads(resource_patch.decode("utf-8"))
        patch_name = patch_data.get("geometry", {}).get("default")
        if isinstance(patch_name, str) and patch_name:
            geometry_name = patch_name
    except (UnicodeDecodeError, json.JSONDecodeError, AttributeError):
        pass
    log("Skin", "resourcePatch_raw=%r decoded=%r geometry=%r persona=%r" % (
        cd.get("SkinResourcePatch"), resource_patch[:120], geometry_name, persona))
    if persona:
        geometry_name = "geometry.humanoid.custom"
    resource_patch = json.dumps(
        {"geometry": {"default": geometry_name}}, separators=(",", ":")
    )

    # PocketMine echoes the client's raw geometry string (usually "null"); the clientData
    # JSON field carries a trailing newline that the binary login SkinData does not.
    geometry = _b64(cd.get("SkinGeometryData")).decode("utf-8", "replace").strip()

    cape = _b64(cd.get("CapeData"))
    if persona or bool(cd.get("CapeOnClassicSkin", False)):
        cape = b""
    if len(cape) != 32 * 64 * 4:
        cape = b""
        cape_w = cape_h = 0
    else:
        cape_w, cape_h = 32, 64

    # PocketMine's LegacySkinAdapter rebuilds the SkinData with the default skinColor,
    # which is the empty string; it never forwards the client's SkinColor field.
    skin_color = ""

    w = ByteWriter()
    w.write_string(skin_id)
    w.write_string("")  # PlayFabId - PocketMine's LegacySkinAdapter sends ""
    w.write_string(resource_patch)
    w.write_bytes(_img(sw, sh, sd))
    w.write_i32(0)  # animations (legacy adapter strips them)
    w.write_bytes(_img(cape_w, cape_h, cape))
    w.write_string("" if persona else geometry)
    w.write_string(config.GAME_VERSION)  # geometry data engine version
    w.write_string("")  # animation data
    w.write_string("")  # cape id
    w.write_string(str(uuid.uuid4()))  # full skin id (must be unique per skin)
    w.write_string("wide")  # LegacySkinAdapter rebuilds SkinData with the default arm size
    w.write_string(skin_color)
    w.write_i32(0)  # persona pieces
    w.write_i32(0)  # piece tint colors
    w.write_bool(False)  # premium
    w.write_bool(False)  # persona is flattened by LegacySkinAdapter
    w.write_bool(False)  # personaCapeOnClassic
    w.write_bool(True)  # primaryUser
    w.write_bool(True)  # override
    return w.get()
