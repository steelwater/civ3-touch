# Can a starting location identify a TILE record?

Milestone 8 Slice 7 · 17 December 2026 · [Research scope](https://drive.google.com/file/d/1dV2Z0wE49xTdfH4FRNjE2jV-gQ5TlSYQ/view)

**Within the pinned OpenCiv3 convention, yes**, given a valid coordinate, even map width and known dimensions. With wrapping disabled, the first record is (0, 0). Rows advance in increasing Y. Even rows use even X and odd rows use odd X. This study cannot establish how the original game orders records.

## Evidence and limits

| Published observation | Reference behavior | Synthetic assumption or check | Still unresolved |
|---|---|---|---|
| [Slice 6](scenario-profiles.md) reports width × height and TILE count of 90 × 84 / 3780, 60 × 120 / 3600 and 60 × 60 / 1800. | [WMAP fields](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/QueryCiv3/BiqSections/Wmap.cs#L8-L27) follow the [resource array](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/QueryCiv3/Biq.cs#L511-L528). The importer assigns [height and width](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/C7Engine/C7GameData/ImportCiv3.cs#L2126-L2132) and [wrap flags](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/C7Engine/C7GameData/ImportCiv3.cs#L2110-L2115) separately. | Half the width times height matches each published count. Use those triples only for arithmetic. | Swapping dimensions preserves area. Counts cannot identify axes or wrapping. |
| The published TILE stride is 49 bytes. | The reader [copies TILE records in order](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/QueryCiv3/Biq.cs#L490-L496). The importer [starts at zero](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/C7Engine/C7GameData/ImportCiv3.cs#L274-L294), [appends and increments](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/C7Engine/C7GameData/ImportCiv3.cs#L367-L368) and [derives each coordinate](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/C7Engine/C7GameData/ImportCiv3.cs#L411-L415). | Compare increasing and decreasing Y with identical parity, width and X direction. | A byte offset alone cannot establish original row order or screen orientation. |
| No private coordinate pairs were used. | [SLOC fields](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/QueryCiv3/BiqSections/Sloc.cs#L6-L11) enter a [separate array](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/QueryCiv3/Biq.cs#L440-L446). The importer [selects the BIQ or fallback](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/C7Engine/C7GameData/ImportCiv3.cs#L1147-L1167), skips owner types ≤1 and [passes X and Y to starting-unit creation](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/C7Engine/C7GameData/ImportCiv3.cs#L1190-L1207) when a start unit is configured. | Treat a location as a coordinate, never as a TILE ordinal. | These calls do not establish a direct SLOC-to-TILE join or original starting-unit behavior. |

For even width W, the [reference importer](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/C7Engine/C7GameData/ImportCiv3.cs#L411-L415) groups records into rows of W/2. Dividing the zero-based index by that row size gives Y as quotient and a column as remainder. Double the column and add the parity of Y to obtain X. The [map's inverse and paired-row conversion](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/C7Engine/C7GameData/GameMap.cs#L37-L51) agree on valid cells. The inverse counts complete rows plus the integer part of X/2. The map [checks bounds and parity](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/C7Engine/C7GameData/GameMap.cs#L85-L101) and can [wrap before lookup](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/C7Engine/C7GameData/GameMap.cs#L103-L122). This experiment disables wrapping. It makes no claim about odd widths, malformed file handling or the original executable.

## Hand-labeled comparison

The [test fixtures](../../scripts/compatibility/test_coordinate_indexing.py) list all twelve invented records A–L per grid in advance. Each pair is (X, Y). The reversed alternative changes only the direction of row traversal. Parity stays tied to the actual Y.

| Grid and row order | A | B | C | D | L |
|---|---|---|---|---|---|
| 6 × 4 increasing | (0, 0) | (2, 0) | (4, 0) | (1, 1) | (5, 3) |
| 6 × 4 decreasing | (1, 3) | (3, 3) | (5, 3) | (0, 2) | (4, 0) |
| 4 × 6 increasing | (0, 0) | (2, 0) | (1, 1) | (3, 1) | (3, 5) |
| 4 × 6 decreasing | (1, 5) | (3, 5) | (0, 4) | (2, 4) | (2, 0) |

On the 6 × 4 grid, (1, 1) selects D in increasing order and G in decreasing order. Both mappings are bijections. An independently established correspondence between a distinctive record and its coordinate on a known asymmetric map would distinguish these two hypotheses. For example, a confirmed D at (1, 1) would rule out decreasing order on that grid. A row transition and the last record would provide further checks. No such original-game observation was made.

## Verification boundary

Run the [host tests](../testing.md) with invented data only. For each of four cases check the complete labels, unique points, all indices, both inverse directions, negative and one-past-edge values, and parity errors. The experiment limits dimensions to positive even widths through six and positive heights through six. These limits are test policy. No file input, scenario parsing, engine conversion or production lookup is added. Original coordinate mapping, multiple-root declarations, lookup precedence and broader compatibility remain unverified.
