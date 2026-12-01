# R13. Game copies and prices

## Game copies: who owns them, how a save writes them

- Game, H-Game only; written only through the editor's Add / Modify form; belong to the account that saves
- Save that does not send copies → unchanged; empty list → saver's copies deleted; only the saver's copies replaced
- Account without a personal list: copies skipped, rest of the save goes through
- At most one copy per account + game + storefront + format; acquired date YYYY, YYYY-MM or YYYY-MM-DD; other values not checked

## A game's ownership

- Derived from the copies: Owned, else Subscription, else Wishlist, else Not Owned; none of these → none

## Prices and hours

- List price = the game's US, JP, TW original price fields
- Server accepts negative numbers on every type: copy price paid, sell price, hours played

## Exchange rates

- Copied by Backup / Pull All (System Configs tab)
- Base currency USD, TWD or JPY; base rate always 1
- Server checks: base and every currency code is USD / TWD / JPY; a real date (full date, YYYY-MM-DD); rates > 0
- Saved: whole rate table replaced; a currency left blank dropped
- No rates stored, or unreadable → rates empty

## Found while checking

1. **Members cannot record game copies**: copies are written only through the editor's entry form — rec: a personal copies route and an editor on the tracker card, as status
2. **Copy values unchecked**: storefront, ownership, format, acquisition, currency stored as sent — rec: check against their option lists

Corrected from the inventory: the … game ownership doc items already match the code
