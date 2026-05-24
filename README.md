# Proxy Advisor Customers Dataset

This is the data repository for:

> Shu, Chong. "The proxy advisory industry: Influencing and being influenced." *Journal of Financial Economics* 154 (2024): 103810.

The dataset identifies which proxy advisors — Institutional Shareholder Services (ISS), Glass Lewis, and Egan-Jones — each U.S. mutual fund family has a contractual relationship with, for each year from 2007 to 2021. The unit of observation is fund family × year, where fund families are identified by CRSP management company code (`mgmt_cd`).

**JFE Version:** [`Click Here`](https://www.sciencedirect.com/science/article/abs/pii/S0304405X24000333)

**SSRN Version (ungated):** [`Click Here`](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3614314)

---

## Dataset

**[`link_fundmgmt_proxyadvisor.csv`](link_fundmgmt_proxyadvisor.csv)**

| Variable | Description |
|---|---|
| `mgmt_cd` | CRSP management company code (fund family identifier) |
| `year` | Calendar year (2007–2021) |
| `ISS_prospectus` | 1 if the fund family has a contractual relationship with ISS; 0 otherwise |
| `GL_prospectus` | 1 if the fund family has a contractual relationship with Glass Lewis; 0 otherwise |
| `EJ_prospectus` | 1 if the fund family has a contractual relationship with Egan-Jones; 0 otherwise |
| `ISS_source` | One example EDGAR prospectus filing mentioning ISS |
| `GL_source` | One example EDGAR prospectus filing mentioning Glass Lewis |
| `EJ_source` | One example EDGAR prospectus filing mentioning Egan-Jones |

**Example rows** (`mgmt_cd = SSB`, State Street):

| `mgmt_cd` | `year` | `ISS_prospectus` | `GL_prospectus` | `EJ_prospectus` | `ISS_source` | `GL_source` | `EJ_source` |
|---|---|---|---|---|---|---|---|
| SSB | 2010 | 1 | 0 | 0 | [filing](https://www.sec.gov/Archives/edgar/data/32339/0001193125-10-039956.txt) | — | — |
| SSB | 2011 | 1 | 0 | 0 | [filing](https://www.sec.gov/Archives/edgar/data/32339/0001193125-11-117162.txt) | — | — |
| SSB | 2012 | 1 | 0 | 0 | [filing](https://www.sec.gov/Archives/edgar/data/32339/0001193125-12-188929.txt) | — | — |
| SSB | 2013 | 1 | 0 | 0 | [filing](https://www.sec.gov/Archives/edgar/data/32339/0001193125-13-176785.txt) | — | — |
| SSB | 2014 | 1 | 0 | 1 | [filing](https://www.sec.gov/Archives/edgar/data/817656/0001193125-14-166973.txt) | — | [filing](https://www.sec.gov/Archives/edgar/data/1040061/0001193125-14-024324.txt) |
| SSB | 2015 | 1 | 0 | 1 | [filing](https://www.sec.gov/Archives/edgar/data/32339/0001193125-15-157600.txt) | — | [filing](https://www.sec.gov/Archives/edgar/data/1040061/0001193125-15-021988.txt) |
| SSB | 2016 | 1 | 0 | 1 | [filing](https://www.sec.gov/Archives/edgar/data/32339/0001193125-16-569624.txt) | — | [filing](https://www.sec.gov/Archives/edgar/data/1040061/0001193125-16-440136.txt) |
| SSB | 2017 | 1 | 1 | 0 | [filing](https://www.sec.gov/Archives/edgar/data/32339/0001193125-17-148890.txt) | [filing](https://www.sec.gov/Archives/edgar/data/1040061/0001193125-17-066024.txt) | — |
| SSB | 2018 | 1 | 1 | 0 | [filing](https://www.sec.gov/Archives/edgar/data/32339/0001193125-18-137290.txt) | [filing](https://www.sec.gov/Archives/edgar/data/1040061/0001193125-18-021690.txt) | — |
| SSB | 2019 | 1 | 1 | 0 | [filing](https://www.sec.gov/Archives/edgar/data/32339/0001193125-19-125242.txt) | [filing](https://www.sec.gov/Archives/edgar/data/1040061/0001193125-19-018922.txt) | — |
| SSB | 2020 | 1 | 1 | 0 | [filing](https://www.sec.gov/Archives/edgar/data/32339/0001398344-20-008435.txt) | [filing](https://www.sec.gov/Archives/edgar/data/1040061/0001193125-20-016885.txt) | — |

---

## Construction

The identification strategy exploits the fact that, since 2004, SEC no-action letters have incentivized mutual funds to disclose their contractual relationships with proxy advisors in their statutory prospectuses. The paper downloads all prospectus amendments (Forms 485BPOS and 485APOS) filed on SEC EDGAR from 2003 to 2021, and searches each document for name variants of the three major proxy advisors. A fund family is classified as a customer of ISS (Glass Lewis, Egan-Jones) in a given year if any fund at the CIK level within the fund family (`mgmt_cd` level) mentions ISS (Glass Lewis, Egan-Jones) by name in a prospectus filed that year. The proxy advisor flags are then aggregated from the filing level up to the fund-family level using CRSP management company codes. The final output is a `mgmt_cd` × `year` panel.

For example, the 2020 prospectus filed by State Street Bank and Trust Company ([filing](https://www.sec.gov/Archives/edgar/data/1040061/0001193125-20-016885.txt)) contains the following passages, which trigger `GL_prospectus = 1` and `ISS_prospectus = 1` for `mgmt_cd = SSB` in year 2020:

> *"With the assistance of Broadridge, Glass, Lewis & Co., LLC ("Glass Lewis") has been selected to provide vote recommendations based on its own internal guidelines."*

> *"In order to facilitate our proxy voting process, we retain Institutional Shareholder Services Inc. ("ISS"), a firm with expertise in proxy voting and corporate governance."*

The full construction procedure is implemented in [`main.py`](main.py). The final output is produced by `link_fundmgmt_proxyadvisor()` and saved to [`link_fundmgmt_proxyadvisor.csv`](link_fundmgmt_proxyadvisor.csv). Section 2.3 of the paper provides additional detail and discussion of potential measurement error.

---

## Required Data

### Required data (not included)

| Source | File / Table | Access |
|---|---|---|
| ISS Voting Analytics | `outside_data/all_npx.csv` — N-PX filing index providing the `npxfileid` used to identify the sample of fund families (`cik` × `year`) | Subscription required (ISS) |
| SEC EDGAR | Prospectus filings (Forms 485BPOS, 485APOS), fetched via the quarterly `master.idx` index files | Public; downloaded automatically by `_get_prospectus_url()` in `main.py` |
| CRSP Mutual Fund Database (via WRDS) | `fund_summary2` and `crsp_cik_map` tables, used to map SEC CIK numbers to CRSP management company codes (`mgmt_cd`) | Subscription required (WRDS) |
| CRSP Mutual Fund Database (via WRDS) | Fund characteristics including total net assets (`tna`), stored in `outside_data/fund_characteristics.csv` | Subscription required (WRDS) |

WRDS credentials should be set as environment variables `WRDS_USERNAME` and `WRDS_PASSWORD` before running the scripts. SEC EDGAR requests require a `SEC_USER_AGENT` environment variable in the format `"Name email@example.com"` (per [EDGAR access policy](https://www.sec.gov/os/accessing-edgar-data)).

---

## Replication: Figure 3

The function `market_share()` in `main.py` replicates Figure 3 of the paper, shown below. The figure is a stacked area chart displaying the total net assets (in trillions of USD) of mutual fund families by proxy advisor subscription from 2007 to 2021. To avoid double-counting assets from fund families that subscribe to multiple proxy advisors, TNA is apportioned equally among all advisors a fund family subscribes to in a given year.

<p align="center">
  <img src="market_share.jpg" width="60%">
</p>

---

## Citation

<sub>
@article{shu2024proxy,<br>
&nbsp;&nbsp;title &nbsp;&nbsp;= {The proxy advisory industry: Influencing and being influenced},<br>
&nbsp;&nbsp;author &nbsp;= {Shu, Chong},<br>
&nbsp;&nbsp;journal = {Journal of Financial Economics},<br>
&nbsp;&nbsp;volume &nbsp;= {154},<br>
&nbsp;&nbsp;pages &nbsp;&nbsp;= {103810},<br>
&nbsp;&nbsp;year &nbsp;&nbsp;&nbsp;= {2024}<br>
}
</sub>
