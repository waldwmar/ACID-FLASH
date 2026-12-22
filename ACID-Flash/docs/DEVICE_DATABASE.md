# Device Database 0.7.0

ACID FLASH includes a local curated starter catalogue of Android model names, aliases,
and codenames. The initial selection is based on the public LineageOS Device
Wiki:

https://lineageos.github.io/lineage_wiki/devices/

The catalogue is searchable by manufacturer, model, alias, or codename. Device
identification uses an exact codename match first and an exact model/alias match
as a fallback. It deliberately does not guess from partial model strings.

## Important limits

- The catalogue currently contains 79 curated records across Xiaomi, Motorola,
Samsung, Realme, ZTE, Google, OnePlus, Huawei, and Honor. It is not a complete
list of Android devices.
- Presence in this catalogue does not guarantee a current LineageOS build. Some older entries are marked as legacy or no longer maintained.
- A device codename alone does not distinguish every regional, carrier, chipset,
  RAM/storage, or board revision.
- A database match is not a ROM compatibility verdict and does not authorize flashing.
- Devices absent from this catalogue remain unknown; ACID FLASH does not invent a codename.

## Attribution

The names, model groupings, and codenames in this curated data subset are
attributed to the LineageOS Device Wiki. The wiki identifies its content as
licensed under Creative Commons Attribution-ShareAlike 3.0 (CC BY-SA 3.0).
This notice applies to the curated catalogue data, not to the independently
written ACID FLASH application code.
