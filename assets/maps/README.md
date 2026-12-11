# World map artwork and coordinates

`c4.webp` and `interlude.webp` are the corresponding `C4.webp` and `IL.webp` files from [L2jBrasil/L2BaseMap, revision 7c02bfd](https://github.com/L2jBrasil/L2BaseMap/tree/7c02bfdf829004e024a5f4ade32ebfbfacbac4e1/images/maps), distributed here unchanged. The upstream project's [MIT license](LICENSE-L2BaseMap.txt) is included. Lineage II and the original game artwork belong to NCSOFT.

Both images are 1812 × 2620. The [upstream map bounds](https://github.com/L2jBrasil/L2BaseMap/blob/7c02bfdf829004e024a5f4ade32ebfbfacbac4e1/js/index.js#L1-L25) span region columns 16–26 and rows 10–25, inclusive. Game coordinates (0, 0) start region (20, 18). Each region covers 32,768 game units. The raster covers X from −131,072 to 229,376 and Y from −262,144 to 262,144. X grows east and Y grows south. These are edge coordinates. Do not clamp off-map points to the nearest edge.

For a game location `(x, y)`, the native pixel position is `((x + 131072) * 1812 / 360448, (y + 262144) * 2620 / 524288)`. Elevation is independent of this surface projection. Use each chronicle's spawn records with its own artwork.

These reference positions fall on the corresponding settlement symbols in both images (native pixels, rounded).

| Settlement | Game X | Game Y | Pixel X | Pixel Y |
| --- | ---: | ---: | ---: | ---: |
| Talking Island Village | −83,800 | 243,000 | 238 | 2524 |
| Giran | 83,550 | 148,600 | 1079 | 2053 |
| Dark Elven Village | 11,500 | 16,500 | 717 | 1392 |
| Aden | 147,450 | 26,700 | 1400 | 1443 |

## Scripted C4 encounters

Some epic bosses are created by encounter scripts outside the normal spawn lists. [The C4 supplement](../../data/boss-spawns-c4.js) records their initial encounter coordinates by NPC ID and links each record to the exact script in L2J Mobius revision `512f97c0de2b15b285cd9eca88ddbb2473f865d5`. These points cover Queen Ant, Core, Orfen, Antharas, Baium, Zaken and Valakas. Baium awakens at the statue's location. The four Antharas definitions share an encounter location and the script selects the form at runtime. Positions saved when a server shuts down, teleport destinations, encounter effects and all-zero placeholders are excluded. See the [data attribution](../../acervo/ATRIBUICAO-C4.md).
