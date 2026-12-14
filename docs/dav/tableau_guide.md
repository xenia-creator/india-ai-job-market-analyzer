# Tableau Public guide: AI/ML job market dashboard

Build a one-page Tableau Public dashboard from the warehouse export. Tableau Public cannot
connect to PostgreSQL, so the star schema is flattened into 3 CSV files.

## 0. Make the files

```
source .venv/bin/activate
python -m analysis.tableau_export        # writes exports/tableau/ (gitignored)
```

| File | Grain | Columns |
|---|---|---|
| `postings.csv` | one row per posting (9,453) | posting_id, role, role_family, source, quarter, first_city, state, region, n_cities, salary_lpa, salary_min, salary_max, min_exp_years, max_exp_years, experience_band, company, is_agency |
| `posting_skills.csv` | one row per posting and skill | posting_id, skill, category |
| `posting_locations.csv` | one row per posting and city | posting_id, city, state, region, weight |

Notes:
- `first_city` is the posting's city with the most postings overall. The warehouse stores a
  posting's cities as a set, without listing order. `state` and `region` in `postings.csv`
  belong to that city. Postings with no city have `Unspecified`.
- `weight` = 1 / number of cities of the posting, so the weights of one posting add up to 1.
  `SUM([Weight])` by state counts every posting once across India (9,453 in total).
- `salary_lpa` is in lakh INR per year: the midpoint of the advertised range. It is empty for
  8,262 postings; only 1,191 advertise a salary.

## 1. Relate the 3 files

1. Open Tableau Public. Under **Connect > To a File**, click **Text file** and choose
   `postings.csv`.
2. On the Data Source page, `postings.csv` is already on the canvas. From the **Files** list
   on the left, drag `posting_skills.csv` onto the canvas next to it. Tableau draws a
   relationship line between them.
3. In the relationship panel, set the fields to **Posting Id = Posting Id**.
4. Click **Performance Options**. Set **Cardinality** to *One* (postings) to *Many* (skills).
   Set **Referential integrity** to *Some records match*, because 78 postings have no skills.
5. Drag `posting_locations.csv` onto the canvas and relate it to `postings.csv` on
   **Posting Id = Posting Id**. Use *One* to *Many* and *All records match*.
6. Do not use Join or Union. A join would copy each posting once per skill and inflate the
   counts. A relationship (logical layer) keeps each table at its own grain.
7. Set the field types in the data grid, using the type icon above each column:
   - `posting_id`: Number (whole)
   - `quarter`: String
   - `is_agency`: Boolean
   - `posting_locations.state`: **Geographic Role > State/Province**
   - `posting_locations.city`: **Geographic Role > City**

## 2. Calculated fields

Create each field with **Analysis > Create Calculated Field**:

| Name | Formula |
|---|---|
| Postings | `COUNTD([Posting Id])` (use the Posting Id from postings.csv) |
| Salaried postings | `COUNTD(IF NOT ISNULL([Salary Lpa]) THEN [Posting Id] END)` |
| Median salary (LPA) | `MEDIAN([Salary Lpa])` |
| Agency share | `COUNTD(IF [Is Agency] THEN [Posting Id] END) / COUNTD([Posting Id])` |
| Salary note | `"Salary from " + STR([Salaried postings]) + " postings"` |

Set the number format of **Agency share** to *Percentage, 1 decimal*. Use the
**Default Properties > Number Format** menu.

## 3. Sheets

### Sheet 1: KPI tiles (4 small sheets)

Make one sheet per tile and name each sheet after its tile:

1. **Postings**: drag *Postings* onto **Text** on the Marks card.
2. **Salaried postings**: drag *Salaried postings* onto **Text**.
3. **Median salary**: drag *Median salary (LPA)* onto **Text**, then drag *Salary note*
   onto **Text** as well. Every salary tile and chart should show how many postings it uses.
4. **Staffing agency share**: drag *Agency share* onto **Text**.

On each tile, click **Text > ...** and set the number to size 28 and bold, with a grey label
line above it. Then set **Format > Shading** to none and hide the sheet title.

### Sheet 2: India state map of postings

1. Double-click **State** from `posting_locations.csv`. Tableau places Longitude and Latitude
   and draws a map.
2. If states show as unknown (a grey "N unknown" badge at the bottom right), use
   **Map > Edit Locations** and set **Country/Region > Fixed: India**.
3. Drag **State** onto **Filters**, untick *Unspecified*, and click **OK**.
4. Drag *Postings* onto **Color**. On the Marks card, set the mark type to **Map** (filled
   states). Click **Color > Edit Colors** and choose a sequential blue palette.
5. Drag *Postings* and **SUM(Weight)** onto **Tooltip**. Edit the tooltip to read:
   `<State>: <Postings> postings listed here (<SUM(Weight)> counting multi-city jobs once)`.
   A job listed in Pune and Mumbai counts once in Maharashtra under *Postings*.

### Sheet 3: Role share by quarter

1. Drag **Quarter** onto **Columns** and *Postings* onto **Rows**.
2. Drag **Role** onto **Color**. Set the mark type to **Bar**, so the bars stack.
3. Right-click *Postings* on Rows and choose **Quick Table Calculation > Percent of Total**.
   Right-click it again and choose **Compute Using > Role**. Each bar now adds up to 100%.
4. Drag **Quarter** onto **Filters** and untick *2025-Q4* and *2026-Q1*: these quarters have
   fewer than 30 postings each.
5. Add this caption with **Worksheet > Show Caption**: "Each quarter comes mostly from one
   source; read shares within a quarter, not growth."

### Sheet 4: Top skills with a role filter

1. Drag **Skill** (posting_skills.csv) onto **Rows** and *Postings* onto **Columns**. Then
   click **Sort descending** in the toolbar.
2. Drag **Role** onto **Filters**, click **All** and **OK**. Then right-click the Role filter
   and choose **Show Filter**. Set it to **Single Value (dropdown)** and add *(All)*.
3. Right-click the Role filter pill and choose **Add to Context**. The pill turns grey.
   Without this step, the Top 15 below is computed before the role filter is applied.
4. Drag **Skill** onto **Filters** again, open the **Top** tab, and choose
   **By field: Top 15 by Postings**.
5. Drag **Category** onto **Color**. Then drag *Postings* onto **Label**, so each bar shows
   its count.

### Sheet 5: Salary by role boxplot

1. Drag **Role** onto **Columns** and **Salary Lpa** onto **Rows**.
2. Turn off **Analysis > Aggregate Measures**. Each posting is now one point.
3. Drag **Salary Lpa** onto **Filters**, choose **Range of values**, and tick
   **Special > Non-null values**.
4. Set the mark type to **Circle**. Set the opacity to 40% and the size small.
5. In the **Analytics** pane, drag **Box Plot** onto **Cell**. The whiskers use the
   1.5 × IQR rule, the same rule as the Statistics page.
6. Title: `Salary by role (LPA) · only postings that advertise a salary`. The *Median salary*
   tile next to this chart shows "Salary from N postings" for the current filters.

## 4. Dashboard (one page)

1. Click **New Dashboard**. Set **Size** to *Fixed*, 1400 × 900, so the layout stays the same
   on Tableau Public.
2. Drag a **Horizontal** container to the top. Drop the 4 KPI sheets into it side by side.
3. For the middle row, drag another **Horizontal** container below. Put **Map** on the left
   (about 45% of the width) and **Role share by quarter** on the right.
4. For the bottom row, drag a third **Horizontal** container. Put **Top skills** on the left
   and **Salary by role** on the right.
5. Global filters: open the **Top skills** sheet and drag **Role Family**, **Quarter** and
   **Source** (all from postings.csv) onto **Filters**. Then:
   - right-click each filter pill and choose **Show Filter**
   - choose **Apply to Worksheets > All Using This Data Source**
   - on the dashboard, move the three filter cards into a vertical container on the right,
     together with the Role dropdown from the Top skills sheet
   - set the Role dropdown to **Apply to Worksheets > Selected Worksheets** and tick only
     *Top skills*, so it stays a local filter
6. Optional click filter: open **Dashboard > Actions > Add Action > Filter**. Set the source
   sheet to *Map*, the target sheets to *All*, and run the action on *Select*. Clicking a
   state then filters the whole page.
7. Add a **Text** object at the bottom with the source line:
   *Data: Naukri (seed scrape), Hugging Face muhammetakkurt/naukri-jobs-dataset
   (CC BY-NC 4.0), Adzuna API. Salary advertised in 1,191 of 9,453 postings.*

## 5. Publish

**File > Save to Tableau Public As...** needs a free Tableau Public account. The workbook and
its data are then **public**, so check before publishing:

- The Hugging Face data is CC BY-NC 4.0. Keep the attribution line and use it only for
  non-commercial purposes.
- Check the Adzuna API terms for showing and sharing their data. If you are unsure, untick
  **Allow workbook and its data to be downloaded by others** in the workbook settings on
  Tableau Public, or filter Source to exclude Adzuna before saving.
- `postings.csv` holds company names but no personal data.

## Check your numbers

With no filters applied, the dashboard should show these numbers. They match
`analysis/output/dav_stats.json`:

- Postings 9,453; Salaried postings 1,191; Median salary 15.0 LPA
- Bengaluru is the largest city, and Karnataka is the darkest state on the map
- Median salary for Data analytics is 8.5 LPA, the lowest of all roles
