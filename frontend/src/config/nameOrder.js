// Which of a record's names it shows, and which it sorts by: the first filled
// name in each order. A copy of app/utils/name_order.py, which the server
// stores search names and orders group lists with;
// tests/unit/test_name_order.py keeps the two in step.

// The detail page title, the group pages, a series on a card or in a picker,
// the library's franchise column.
export const DISPLAY_ORDER = ["cn", "en", "roman", "alt", "jp", "kr"];

// Every title sort and every series sort. Latin names lead.
export const SORT_ORDER = ["en", "roman", "cn", "alt", "jp", "kr"];

// Media types that display in SORT_ORDER: Western comics are known by their
// English titles.
export const SORT_ORDER_DISPLAY_TYPES = ["comic"];
