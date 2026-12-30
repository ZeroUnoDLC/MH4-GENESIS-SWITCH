"""The two RomFS images of the game folder: known SHA-256 of EUR v1.1.0 (from the first good dump; one witness)."""
from .errors import Refusal

KNOWN = {
    "romfs.bin": "67f0bf077301d4445da0a4f805964fdc4c55b485d1414a643eedfc6de21688ef",
    "update_romfs.bin": "d6fd78d598e7296e5b2827a2891b092f9d41cbc0a1c1281427c49ef95a289c0b",
}


def decide(name, size, sha256, allow_unknown):
    """[] when the hash is the known one; a warning list when it differs and the player allowed it; else a Refusal."""
    if name not in KNOWN:
        raise ValueError(name)
    sha = sha256.lower()
    if sha == KNOWN[name]:
        return []
    other = [n for n, h in KNOWN.items() if n != name and h == sha]
    if other:
        raise Refusal(f"{name} holds the content of {other[0]}: the base and the update are swapped.",
                      f"{name} tiene el contenido de {other[0]}: la base y la actualización están cambiadas.")
    if not allow_unknown:
        raise Refusal(
            f"{name} ({size} bytes) has SHA-256 {sha}, which is not the known one for EUR v1.1.0. "
            "A different RomFS may be a damaged or modified dump. Run again with --allow-unknown-romfs "
            "only if you accept that it is untested.",
            f"{name} ({size} bytes) tiene SHA-256 {sha}, que no es el conocido de EUR v1.1.0. "
            "Puede ser un volcado dañado o modificado. Usa --allow-unknown-romfs sólo si aceptas que no está probado.", key="romfs-unknown")
    return [f"WARNING: {name} (SHA-256 {sha}) differs from the known EUR v1.1.0 RomFS: UNTESTED, "
            "the game may misbehave."]
