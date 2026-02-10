# Lovable Mega Prompt — Google Maps Business Scraper

> Copy everything below the line and paste it into Lovable as your prompt.

---

Build me a full-stack Google Maps Business Scraper web application with the following detailed specifications:

## Core Concept

A professional, modern web app where the user enters one or more keywords (e.g., "plumbers in Chicago", "dentists in Miami"), and the app scrapes Google Maps to extract full business listing data for each keyword. The results are displayed in a rich data table and can be exported to CSV/Excel/JSON.

---

## Tech Stack

- **Frontend:** React + TypeScript + Tailwind CSS + shadcn/ui
- **Backend / API Layer:** Supabase Edge Functions (Deno)
- **Database:** Supabase (PostgreSQL) for storing scrape history and results
- **Scraping Engine:** Use the **SerpAPI Google Maps API** (`serpapi.com`) as the data source. This calls Google Maps search results via SerpAPI's endpoint, which handles proxies/rotation internally so Google cannot block the requests. Alternatively support **Outscraper API** (`outscraper.com`) as a second provider option.
- **State Management:** React Query (TanStack Query) for async data fetching

---

## Pages & Layout

### 1. Dashboard / Home Page (`/`)
- Clean, minimal hero section with app title "GMaps Scraper Pro" and subtitle "Extract Google Maps business data at scale — just enter your keywords."
- A large keyword input area (textarea) where the user can type or paste multiple keywords, one per line.
- Settings panel (collapsible sidebar or modal) with:
  - **Max results per keyword** — dropdown: 20, 50, 100, 200 (default 20)
  - **Country/Region filter** — dropdown with common countries (US, UK, Canada, Australia, etc.) or "Auto-detect"
  - **Language** — dropdown (English, Spanish, French, etc.) default English
  - **API Provider** — toggle between "SerpAPI" and "Outscraper" (default SerpAPI)
  - **API Key input** — text field where user pastes their SerpAPI or Outscraper API key. Store it in localStorage so they don't have to re-enter it. Show a lock icon and mask the key after entry.
- Big primary CTA button: **"Start Scraping"**
- Below the button, show a live progress section during scraping:
  - Progress bar showing `keyword X of Y`
  - Current keyword being scraped
  - Count of businesses found so far
  - Estimated API credits used

### 2. Results Page (`/results`)
- Full-width data table (use shadcn/ui DataTable with TanStack Table) showing all scraped businesses
- **Columns:**
  - Checkbox (for bulk selection)
  - Business Name
  - Address
  - Phone Number
  - Website (clickable link, opens in new tab)
  - Rating (show star icons + number)
  - Total Reviews
  - Category / Type
  - Google Maps URL (clickable link)
  - Hours (Open Now badge if applicable)
  - Keyword (which keyword this result came from)
- **Table Features:**
  - Column sorting (click header to sort asc/desc)
  - Global search / filter bar
  - Column visibility toggle (show/hide columns)
  - Pagination (25, 50, 100 per page)
  - Row selection with "Select All" checkbox
- **Export Bar** at the top of the table:
  - "Export CSV" button
  - "Export Excel" button
  - "Export JSON" button
  - "Export Selected Only" toggle
  - "Copy Emails" button (if email data exists)
  - "Copy Phones" button — copies all phone numbers to clipboard

### 3. History Page (`/history`)
- List of previous scrape sessions stored in Supabase
- Each entry shows: date, keywords used, total results, status (completed/failed)
- Click to re-view the results from that session
- Delete button to remove old sessions

### 4. Settings Page (`/settings`)
- API key management (add/update/remove keys for SerpAPI and Outscraper)
- Default scrape settings (max results, country, language)
- Theme toggle (light/dark mode)
- Data retention settings (auto-delete results older than X days)

---

## Backend: Supabase Edge Function — `/functions/v1/scrape-gmaps`

Create a Supabase Edge Function that:

1. Receives a POST request with body:
```json
{
  "keywords": ["plumbers in Chicago", "dentists in Miami"],
  "max_results": 20,
  "country": "us",
  "language": "en",
  "api_provider": "serpapi",
  "api_key": "user_api_key_here"
}
```

2. For each keyword, calls the SerpAPI Google Maps endpoint:
```
GET https://serpapi.com/search.json?engine=google_maps&q={keyword}&ll=@{lat},{lng},{zoom}&type=search&api_key={key}
```
   - Parse the `local_results` array from the response
   - Extract: `title`, `address`, `phone`, `website`, `rating`, `reviews`, `type`, `gps_coordinates`, `place_id`, `data_id`, `thumbnail`, `operating_hours`
   - If `max_results > 20`, handle SerpAPI pagination using the `start` parameter (increment by 20)
   - Add a 1-2 second delay between pagination calls

3. If provider is "Outscraper", call:
```
GET https://api.app.outscraper.com/maps/search-v3?query={keyword}&limit={max_results}&language={lang}&region={country}
```
   with header `X-API-KEY: {key}`

4. Return the combined results as JSON:
```json
{
  "success": true,
  "total": 42,
  "results": [
    {
      "name": "ABC Plumbing",
      "address": "123 Main St, Chicago, IL",
      "phone": "+1-312-555-0100",
      "website": "https://abcplumbing.com",
      "rating": 4.7,
      "reviews": 234,
      "category": "Plumber",
      "google_maps_url": "https://www.google.com/maps/place/...",
      "latitude": 41.8781,
      "longitude": -87.6298,
      "hours": "Mon-Fri 8AM-6PM",
      "keyword": "plumbers in Chicago"
    }
  ]
}
```

5. Store results in a Supabase table `scrape_sessions` and `scrape_results`.

---

## Database Schema (Supabase)

### Table: `scrape_sessions`
| Column       | Type        | Notes                        |
|-------------|-------------|------------------------------|
| id          | uuid (PK)   | auto-generated               |
| created_at  | timestamptz | default now()                |
| keywords    | text[]      | array of keywords            |
| total_results | integer   |                              |
| status      | text        | 'pending', 'running', 'completed', 'failed' |
| settings    | jsonb       | max_results, country, etc.   |

### Table: `scrape_results`
| Column          | Type        | Notes                       |
|----------------|-------------|-----------------------------|
| id             | uuid (PK)   | auto-generated              |
| session_id     | uuid (FK)   | references scrape_sessions  |
| name           | text        |                             |
| address        | text        |                             |
| phone          | text        |                             |
| website        | text        |                             |
| rating         | numeric     |                             |
| reviews        | integer     |                             |
| category       | text        |                             |
| google_maps_url | text       |                             |
| latitude       | numeric     |                             |
| longitude      | numeric     |                             |
| hours          | text        |                             |
| keyword        | text        | which keyword matched       |
| raw_data       | jsonb       | full API response for record|

---

## Anti-Blocking Strategy (CRITICAL)

Since we use SerpAPI or Outscraper as intermediary APIs, blocking is handled at their layer. But additionally implement:

1. **Rate Limiting on Frontend** — Disable the "Start Scraping" button while a scrape is in progress. Show a cooldown timer (30 seconds) between consecutive scrape jobs.
2. **Pagination Delays** — When fetching multiple pages of results for a single keyword, add a random delay between 1-3 seconds between each API call in the Edge Function.
3. **Retry Logic** — If an API call fails (429/500/timeout), retry up to 3 times with exponential backoff (2s, 4s, 8s). Show retry status in the UI.
4. **Keyword Queuing** — Process keywords sequentially (one at a time) with a 2-second gap between keywords. Show a queue in the UI.
5. **API Key Validation** — Before starting a scrape, make a small test call to validate the API key. Show a clear error if the key is invalid or out of credits.
6. **Credit Estimation** — Before scraping, show the user an estimate of how many API credits will be consumed (keywords * ceil(max_results/20) calls).

---

## UI/UX Requirements

- **Dark mode by default** with a toggle for light mode
- Use shadcn/ui components throughout (Button, Input, Textarea, Table, Card, Badge, Dialog, Sheet, Tabs, Progress, Toast)
- Color scheme: dark navy background (#0f172a), electric blue accents (#3b82f6), green for success states (#22c55e)
- Responsive design — works on desktop and tablet
- Use **Lucide React icons** everywhere (Search, Download, Copy, Trash, Settings, RefreshCw, MapPin, Phone, Globe, Star, Clock, ChevronDown, etc.)
- Loading states: skeleton loaders on the table, spinner on buttons
- Toast notifications for: scrape started, scrape completed, export done, errors
- Empty states with illustrations when no results yet
- Smooth page transitions

---

## Additional Features

1. **Duplicate Detection** — If the same business (matched by name + address) appears across multiple keywords, flag it with a "Duplicate" badge and allow the user to filter duplicates out.
2. **Keyword Templates** — Provide a dropdown with common keyword templates:
   - `{service} in {city}` — user fills in service and city
   - `{service} near {location}`
   - `best {service} in {city}`
   The template auto-generates the keyword string.
3. **Bulk Keyword Upload** — Allow uploading a .txt file with one keyword per line.
4. **Map Preview** — Optional: show a small map (using Leaflet or similar free map) with pins for all scraped businesses using their lat/lng coordinates.
5. **Quick Stats Cards** — At the top of the results page, show cards:
   - Total Businesses Found
   - Average Rating
   - Businesses with Website
   - Businesses with Phone Number
   - Keywords Processed

---

## Error Handling

- If the API key is missing, show a prominent banner: "Please add your API key in Settings to start scraping."
- If API returns 0 results for a keyword, show that keyword in the progress as "0 results" with a warning icon.
- If all keywords return 0 results, show a helpful message: "No results found. Try broader keywords or a different location."
- Network errors should show a retry button.
- Rate limit errors (429) should show: "API rate limit reached. Waiting before retry..."

---

## File Export Specifications

- **CSV:** Standard comma-separated, UTF-8 with BOM for Excel compatibility. Include all columns.
- **Excel (.xlsx):** Use a library like `xlsx` or `exceljs`. Include column headers styled bold. Auto-width columns.
- **JSON:** Pretty-printed with 2-space indent. Array of objects.
- Filename format: `gmaps_scrape_{keyword_slug}_{YYYY-MM-DD}.{ext}`

---

Build this entire application now. Start with the database schema, then the Edge Function, then the frontend pages in order: Dashboard, Results, History, Settings. Make sure everything is connected and functional end-to-end.
