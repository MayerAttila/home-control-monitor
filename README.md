# Home Control Monitor

A szolgáltatás olvasási jogosultsággal figyeli a Jetson erőforrásait és a helyi szolgáltatásokat. Nem igényel Docker socketet vagy saját adatbázist.

## Indítás

Linuxon Python 3.10+ standard könyvtárral futtatható. Indítsd a `python3 -B monitor.py` paranccsal. A GET http://127.0.0.1:8765/status JSON-t ad vissza. A port maradjon a helyi gépen, távolról SSH-alagúttal érd el. A médialemez figyeléséhez állítsd be a MEDIA_MOUNT és MEDIA_UUID változókat.

## Ellenőrzés

A repó gyökerében futtasd a `python3 -B -m unittest` parancsot. A tesztekhez nem kell Jetson vagy élő fiók.

A systemd egység és a [Jetson telepítési útmutató](https://github.com/MayerAttila/home-control/tree/main/infrastructure/jetson-monitor) a parent repóban található.
