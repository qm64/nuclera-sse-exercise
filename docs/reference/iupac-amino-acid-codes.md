# IUPAC one-letter codes for amino acids

The application reads its allowed alphabet from
[`data/amino-acids.csv`](../../data/amino-acids.csv). That file is the single
source of the codes. This page records where the codes come from.

## Source

- DNASTAR SeqMan Pro Help, "IUPAC Codes for Amino Acids",
  <https://www.dnastar.com/SeqMan_Pro_Help/index.html#!Documents/iupaccodesforaminoacids.htm>
- The exercise brief refers to this table for valid one-letter codes.
- Transcribed by hand from a browser view on 2026-12-02. The site refuses
  automated fetches.

## Columns in the CSV

| Column | Content |
| --- | --- |
| `code` | One uppercase letter |
| `three_letter` | Three-letter code, from the source |
| `name` | Amino acid name, from the source |
| `kind` | `standard`, `non_standard`, or `ambiguity`. Not in the source; added so that the allowed set can be filtered by kind. |

## Kinds

| Kind | Count | Codes |
| --- | --- | --- |
| `standard` | 20 | `ACDEFGHIKLMNPQRSTVWY` |
| `non_standard` | 2 | `O` (pyrrolysine), `U` (selenocysteine) |
| `ambiguity` | 4 | `B`, `J`, `X`, `Z` |

The source table lists all 26 letters A–Z.
