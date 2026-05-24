from required_packages import *

def _append(self, other, ignore_index=False, **kwargs):
    """Compatibility shim for pandas.DataFrame.append (removed in pandas 2.0)."""
    rhs = other if isinstance(other, pd.DataFrame) else pd.DataFrame([other])
    return pd.concat([self, rhs], ignore_index=ignore_index, **kwargs)
pd.DataFrame.append = _append

def find_between(s, first, last):
    try:
        start = s.index(first) + len(first)
        end = s.index(last, start)
        return s[start:end]
    except ValueError:
        return ""

def RepresentsInt(s):
    try:
        int(s)
        return True
    except ValueError:
        return False

def cik_mgmtcd_map(load=True):
    """
    Build a mapping from SEC CIK x year to CRSP management company code (mgmt_cd).

    Strategy: join CRSP fund_summary2 (fund-level characteristics) with crsp_cik_map
    (crsp_fundno → SEC registrant CIK) using crsp_fundno as the linking key.
    When a CIK maps to multiple mgmt_cd values in the same year (e.g., after an
    acquisition), keep the one with the largest total TNA.

    Parameters
    ----------
    load : bool
        If True, read the pre-built CSV from processed_data/.
        If False, rebuild from WRDS and overwrite the CSV.

    Returns
    -------
    DataFrame with columns: cik, year, mgmt_cd, mgmt_name
    """
    if load == False:
        db = wrds.Connection(wrds_username=os.getenv('WRDS_USERNAME'), wrds_password=os.getenv('WRDS_PASSWORD'))

        # crsp_cik_map links each share-class (crsp_fundno) to the SEC registrant CIK (comp_cik)
        crsp_cik_map = db.get_table(library='crsp', table='crsp_cik_map')[['crsp_fundno', 'comp_cik']]

        crsp = db.get_table(library='crsp', table='fund_summary2',
                            columns=['tna_latest', 'mgmt_name', 'fund_name',
                                     'crsp_fundno', 'caldt', 'summary_period2', 'mgmt_cd'])

        # CRSP encodes missing TNA as -99 in the raw data
        crsp['tna_latest'] = crsp.tna_latest.replace(-99, 0).astype('float')

        # summary_period2 == 'AQ' selects annual/quarterly fiscal-year-end snapshots,
        # avoiding monthly duplicates that would inflate the panel
        crsp = crsp[crsp.summary_period2 == 'AQ']
        crsp['year'] = pd.to_datetime(crsp.caldt, format='%Y-%m-%d').dt.year
        crsp = crsp.drop_duplicates(['crsp_fundno', 'year'])

        # Join fund characteristics to CIK via crsp_fundno
        merged_map = pd.merge(
            crsp[['crsp_fundno', 'year', 'mgmt_cd', 'tna_latest', 'mgmt_name']],
            crsp_cik_map,
            on='crsp_fundno'
        )
        merged_map = merged_map[merged_map.mgmt_cd.notnull()]
        merged_map = merged_map[merged_map.comp_cik.notnull()]

        # Compute total TNA per (CIK, year, mgmt_cd) group to use as a tiebreaker.
        # A single CIK can map to multiple mgmt_cd values in the same year — e.g.,
        # CIK 1081400 appears under both Wells Fargo and Evergreen after acquisition.
        # Sorting descending by tna_sum and keeping the first row resolves ties by
        # retaining the mgmt_cd that manages the most assets for that CIK-year.
        merged_map['tna_sum'] = merged_map.groupby(['comp_cik', 'year', 'mgmt_cd']).tna_latest.transform('sum')
        merged_map = merged_map.sort_values(['comp_cik', 'year', 'tna_sum'], ascending=False)

        family = merged_map.drop_duplicates(['comp_cik', 'year'], keep='first')
        family = family.rename(columns={'comp_cik': 'cik'})
        family = family[['cik', 'year', 'mgmt_cd', 'mgmt_name']].sort_values(['cik', 'year'])
        family.to_csv('processed_data/cik_mgmtcd_map.csv', index=False)
    else:
        family = pd.read_csv('processed_data/cik_mgmtcd_map.csv', sep=',')
    return family