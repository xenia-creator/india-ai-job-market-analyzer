# DAV findings: AI/ML job market in India

Source: `analysis/dav_analysis.ipynb` on the KDD warehouse (9,453 cleaned postings from
Naukri seed, Naukri HF and Adzuna). Numbers are in `analysis/output/dav_stats.json`,
figures in `docs/dav/figures/`. **Salary is advertised in only 1,191 of 9,453 postings
(12.6%)**; every salary finding uses those postings only (Naukri HF and Adzuna; the seed
file has no salary). Salary = midpoint of the advertised range, in lakh INR per year (LPA).
Tests use a 0.05 significance level.

1. **Preprocessing removed 41% of raw rows.** 16,127 raw rows became 9,453 postings:
   3,284 outside the time window, 2,921 outside the AI/ML and Data roles, 469 duplicates.
   Minimum experience was 100% missing as a field in Naukri HF and Adzuna; parsing the
   experience text brought Naukri HF to 0.0% missing (10,432 recovered).
2. **Salary is mostly hidden.** 6,697 of 7,664 in-scope Naukri HF postings say "Not
   disclosed". Salaried postings (n = 1,191): median 15.0 LPA, mean 17.3, IQR 9.5 to 22.5.
   Mean above median means a right-skewed distribution, so the tests are rank based.
3. **Experience pays (Spearman).** rho = 0.595, p = 5.9e-100, n = 1,034 postings with salary
   and experience: reject H0
   (157 salaried postings, 154 of them Adzuna, state no minimum experience). Median salary by minimum experience: 0-1 yrs 4.6 LPA,
   2-4 yrs 12.0, 5-7 yrs 18.6, 8+ yrs 26.9; the linear trend adds about 2.7 LPA a year.
4. **Roles pay differently (Kruskal-Wallis).** H = 192.6, df = 6, p = 7.3e-39,
   epsilon^2 = 0.16, n = 1,187 (NLP excluded: only 4 salaries, below the 5 needed per group): reject H0. Data analytics has
   the lowest median (8.5 LPA, n = 280) against data engineering 18.4 (n = 482) and
   generative AI 20.0 (n = 62).
5. **Role mix depends on region, but weakly (chi-square).** chi2 = 234.4, df = 28,
   p = 1.8e-34, Cramér's V = 0.089, n = 7,411 single-region postings: reject H0. The South
   has more data engineering than expected (1,908 vs 1,723), the West more data analytics
   (527 vs 410). 7 of 40 cells have expected count < 5 (under the 20% rule of thumb).
6. **35 salary outliers (2.9%), all high.** IQR rule fences are -10.0 and 42.0 LPA, so no
   low outliers exist; 17 of the 35 are data engineering postings, the maximum is 115 LPA.
7. **Data engineering is the largest role.** 3,837 of 9,453 postings (40.6%), then data
   analytics 2,053 and data science 1,621; NLP has only 80.
8. **Python, ML and SQL are the core skills.** Machine learning 2,546 postings, Python 2,511,
   data analysis 2,412, SQL 1,906. The ML and deep learning category appears in 97% of
   computer vision and 94% of ML postings; the generative AI category in 68% of generative
   AI postings but in 0% of data analytics and data engineering postings.
9. **Bengaluru leads by far.** 3,438 postings (36% of all), then Hyderabad 1,949,
   Pune 1,647, Chennai 1,278 and Mumbai 1,153.
10. **South pays more than West and North (descriptive).** Median salary South 16.0 LPA
    (n = 463), North 13.0 (n = 150), West 12.0 (n = 222); postings listed across several
    regions 18.8 (n = 173). East (n = 5) and Central (n = 9) are too small to compare.

Caveats: each quarter comes mostly from one source, so quarters describe the sample, not
market growth. Naukri HF is 77% of postings and 79% of salaries.
