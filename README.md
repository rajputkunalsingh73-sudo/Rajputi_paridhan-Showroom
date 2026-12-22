# Rajputi Showroom: storefront, 3D showroom and shopkeeper dashboard

> **Premium upgrade:** see [UPGRADE_NOTES.md](UPGRADE_NOTES.md) for the new hero, collections, filters, product page, checkout, three-step upload and dashboard. Tests: `python manage.py test tests` (147).

A Django 5 project styled after the shop's own banner (burgundy and gold, arch frames, round gold-ring medallions, Devanagari wordmark). The site opens with **one** scroll-driven 3D showroom: scrolling flies the camera through the real 3D model, and "Explore freely" lets visitors drag around in the same view. There is no second 3D viewer, video or showroom page. Plus product catalogue, cart, checkout (COD and Razorpay), WhatsApp ordering, customer accounts and a separate shopkeeper dashboard.

This is a **new project**. Your original handoff zip is untouched, so it is your backup.

## Run it on your computer

```bash
python -m venv venv && source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                    # then edit it (DJANGO_DEBUG=1 for local use)
python manage.py migrate
python manage.py seed_categories                        # the six starter categories, sizes, shop settings
python manage.py create_shopkeeper --username shop --email you@example.com
python manage.py seed_demo                              # OPTIONAL: labelled sample products to preview the layout
python manage.py runserver
```

* Website: http://127.0.0.1:8000/
* Shopkeeper dashboard: http://127.0.0.1:8000/dashboard/ (sign in with the account you just created)
* Remove sample products any time: `python manage.py seed_demo --remove`

## First things the shopkeeper should do (Dashboard > Shop settings)

Shop name, logo, tagline, your own story (About text), address, phone, **WhatsApp number with country code (e.g. 919876543210)**, hours, Instagram/Facebook, the Google Maps *Embed a map* link, delivery charge, free-delivery threshold, Cash on Delivery on/off, and the four policy texts. Nothing about the business is hard-coded; empty fields are simply hidden on the site.

Then add products: Dashboard > Products > Add a product. Pick several photographs at once (from a phone gallery or camera). They are checked, converted to WebP and thumbnailed automatically.

## Where things are

| Folder | Purpose |
|---|---|
| `core/` | Homepage, About, Contact, 3D showroom page, shop settings, enquiries, SEO (sitemap, robots), security headers, rate limiting |
| `catalog/` | Categories, products, sizes, colours, photos (secure image pipeline), shop/search/filter pages |
| `cart/` | Session cart (server-side prices and stock checks) |
| `orders/` | Checkout, orders, order history, tracking, cancellation, stock handling |
| `payments/` | Razorpay order creation, signature verification, webhook, refund tracking |
| `accounts/` | Registration, login, profile, addresses, wishlist |
| `dashboard/` | Shopkeeper dashboard (staff only) |
| `static/showroom/` | `frames/` (scroll film, 180 frames desktop + phone), `models/showroom.glb` (for Explore freely), posters, `stage.js` (the single scrolling screen) |
| `static/brand/` | Crest, portrait and product medallions cut from the shop banner; lattice and corner ornaments |
| `static/vendor/` | Self-hosted Three.js r170 and GSAP 3.12.5 + ScrollTrigger (no CDN, strict CSP) |
| `tests/` | 117 automated tests |

## The 3D opening (one screen only)

* The site opens with a scrolling walk through your new 3D showroom model (`showroom_walls_v3_1.zip`). Scrolling plays 180 pre-rendered frames of a camera walk through the model, so it is smooth even on phones (desktop frames about 25 MB, phone frames about 11 MB, loaded progressively; phones get portrait frames automatically).
* **Smoothness work:** frames are decoded off the main thread into a small sliding window (so memory stays low and scrolling never waits for an image to decode); the two neighbouring frames are blended so slow scrolling glides instead of stepping; easing is frame-rate independent (the same at 60 Hz and 120 Hz); scrolling reads no layout, and only compositor-friendly properties move. On phones the screen uses the large viewport height so the browser's address bar does not make it jump. Four chapter dots on the left jump to a chapter, a gold line shows progress, and the last caption has Continue and Visit us buttons.
* "Explore freely" loads the same model (2.7 MB, compressed from 8.3 MB) into this same screen so visitors can drag and pinch around it; "Back to scroll tour" returns. Fullscreen and "Skip to shop" are in the corner. The model is only downloaded if someone clicks.
* The navbar no longer has a "3D Showroom" link; there is no separate viewer, video or showroom page.
* Visitors with reduced-motion or data-saver on, or whose browser cannot show the film, see a poster plus four photographs instead.
* To change the captions edit `CAPTIONS` in `core/views.py` (Hindi title, English title, text, and the scroll range it shows over, 0 to 1).
* To rebuild the frames or model, use the Blender files in your `showroom_walls_v3_1.zip` (`blender/` folder and its README).
* Limits noted by the model's author: room size and shelf counts were estimated from four photos; some packaged fronts are photo crops that include price tags or brand labels; lighting is simple, so it is not fully photorealistic.

## Shopkeeper link in the navbar

The navbar has a gold "Shopkeeper" button (it reads "Upload items" once the owner is signed in). It opens `/dashboard/upload/`: signed-out visitors are taken to the shopkeeper sign-in and then straight to the upload page; a signed-in customer sees a polite "For the shopkeeper only" page. The link is public but the pages are protected (staff-only, sign-in rate-limited, hidden from search engines). To hide the button completely, delete the `nav__shop` line in `templates/base.html`.

## Upload items and 360° views

* **Dashboard > Upload items** (`/dashboard/upload/`) is a separate, phone-friendly page for adding a piece in three steps: photos, details, and an optional 360° view. The item code is made for you if you leave it blank. The "Full product form" is still there for detailed edits.
* **360° view:** the shopkeeper puts the item on a table, turns it a little each time and takes 16 to 36 photos (8 minimum, 72 maximum), then chooses them all. Photos are put in order by file name (so keep the camera's own numbering), checked, shrunk and saved as small WebP files. A live preview on the upload page shows the turn before publishing; "Turn the other way" reverses it.
* **On the website:** products with a 360° view open on it first: it turns by itself and stops when touched; drag or swipe to turn, use the slider, or the arrow keys. A "Photos" button shows the normal pictures, and cards show a gold 360° badge. If the frames fail to load, the page falls back to the photos.
* On a product's edit page the shopkeeper can replace or remove the 360° view.
* The phone's photos are shrunk in the browser before sending (a 30-photo spin becomes a few MB). Make sure your web server allows large uploads (see DEPLOYMENT.md).

## Motion and touch (laptop and phone)

All animation uses only transform and opacity so it stays smooth on phones, and it switches itself off for visitors who set "reduce motion". Nothing is hidden if JavaScript fails.

* **Whole site:** header hides when scrolling down and returns on scroll up; thin gold scroll-progress line on inner pages; staggered scroll reveals (headings with a drawing gold rule, cards whose photo settles in, medallions that pop in, gold band with a light sweep); images fade in as they load; underline slide on the desktop menu; smooth page-to-page cross-fade in browsers that support it.
* **Buttons and feedback:** pressed feel on every button, light sheen on hover for mouse users, "Added" confirmation, a gold dot that flies to the cart and bumps the cart icon, a pop on the wishlist heart, toast messages.
* **Phone specifics:** animated slide-down menu with the page locked behind it, quick view opens as a bottom sheet, swipe left/right on product photos, a sticky Add to cart / WhatsApp bar that appears only after the main buttons scroll away, shorter reveal distances, no hover-only effects on touch screens.
* **Home page:** gold sheen across the wordmark (three passes), gentle parallax of the portrait inside its arch, medallions floating up one by one.
* Tune or remove effects in `static/css/site.css` (section "Motion and touch layer") and `static/js/site.js`.

## Your shop details

Loaded from your banner: name (राजपूती परिधान / Rajputi Paridhan), owner, both phone numbers, address, Instagram, WhatsApp group, Google Maps link. The WhatsApp ordering number was set to the first phone (6265585783) because the banner does not say which number is on WhatsApp: change it in Dashboard > Shop settings if needed. Business hours were not on the banner, so they are blank.

## Design

Palette from the banner: burgundy `#560a16` / `#3a060f`, antique-gold gradient (`#f4df9f` to `#a97f2f`), cream `#f6ecd8`. Type: Yatra One (Devanagari wordmark and Hindi headings), Cormorant Garamond and Jost (English), Hind (Hindi text), loaded from Google Fonts with fallbacks. Design references reviewed: Awwwards luxury and fashion collections, plus the GSAP and Three.js documentation for the scroll and 3D techniques. Nothing was copied.
