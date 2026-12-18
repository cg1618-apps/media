# Drawing images

Last verified: 2026-12-10

The detail behind [design rules](../design-system.md#rules) 8 and 9. The URL and
focus helpers are in [covers.js](../components/lib.md#coversjs).

## Rule 8: every image is drawn by `LazyImage`

`components/ui/LazyImage.jsx` is a drop-in `<img>`, same props, and the only file
that draws a raw one. `src/lazy-images.test.js` fails on an `<img` anywhere else.

**Why native `loading="lazy"` is not enough.** The browser starts an image once it
comes within a screen or two of view and never cancels it, so a fast scroll through a
library fires every cover it passes. Every cover is a gated request
(`/api/covers/<key>`), so a hundred of them hold the server's workers and its
database pool, and the click that follows waits behind them.

**What it does instead:**

- It withholds `src` until the image has stayed within 200px of the screen for
  `DWELL_MS` (150ms), and takes it away again if the image leaves before it finished
  loading, which aborts the request.
- An image already on screen when it mounts loads at once, so a detail page's cover
  does not wait and there is no above-the-fold exception.
- Without an `IntersectionObserver` (jsdom) it hands `src` over straight away, with
  `loading="lazy"`.

**Two more habits keep a long list cheap:**

- The library grids draw their cards a batch at a time, 60 and then 60 more as the
  end of the grid nears the screen
  ([useIncrementalList](../components/data-layer.md#useincrementallist)).
- Anything drawn at card size or smaller (a library card, a tracker row, a cast face,
  a relation node) asks for the small version through `thumbUrl(url)`: a cover's
  `?size=thumb` (400px on the long edge), or a library upload's `library/thumbs/`
  copy. A detail page's own cover keeps the original.

## Rule 9: cropped images keep their focal point

An owner's image (an entry's cover, a person's or character's photo, a studio's or
publisher's logo, a cast photo) is drawn cropped with `object-cover`, which shows the
centre unless told otherwise.

**The value.** Each carries a focus: `cover_image_focus`, `photo_focus`,
`logo_focus`, `display_photo_focus` or `display_logo_focus`. It is `"X% Y%"`,
optionally zoomed (`"X% Y% 1.5"`) or fitted (`"X% Y% fit"`), and null for centred.

**Applying it.** Every cropped render uses `style={focusStyle(focus)}` from
`lib/covers.js`, the one place the value becomes CSS: `object-position` for the point,
a `scale()` about that point for a zoom, and `object-fit: contain` on the
`--color-surface-2` inset colour for fit.

**The frame.** Because a zoom scales the image, every focused image fills
(`w-full h-full`) a frame of its own that is `overflow-hidden`. An image sized as its
own frame would spill over its neighbours, so it is wrapped in one instead.

**Borrowed covers.** A group's cover is borrowed from an entry, so the group resolvers
return `{ url, focus }` and the borrowed focus travels with the URL.

**Images without a focus** say so with `data-focus="none"` when they use
`object-cover`:

- the image library's thumbnails (on `/images` and in `ImagePicker`'s library modal),
  whose focus belongs to each owner the file is attached to rather than to the file;
- an external search result (`ExternalSearchBox`), which is not stored at all;
- a picture in a person's works gallery (`WorkGallery`, `WorkImagesEditor`), which has
  no focal point;
- a book unit's cover (`UnitCoverThumb`), an owner's image but drawn only as a small
  thumbnail beside the unit's name, where `book_unit` has no focus column to aim it.

Quote and meme images are drawn uncropped, so they carry no focus.

`src/focus-images.test.js` guards both the focus and the clipping frame.
