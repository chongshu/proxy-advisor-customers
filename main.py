from required_packages import *
from helper import *


def _define_sample():
    """
    Load the NPX vote file and extract the universe of CIK x year pairs to study.

    npxfileid encodes the year as a two-digit number between the first and second
    dash (e.g. 'abc-03-xyz' → 2003). Rows where the year cannot be parsed are
    dropped via np.nan.

    Returns
    -------
    DataFrame with columns: cik, year (one row per unique fund-year)
    """
    all_npx = pd.read_csv('outside_data/all_npx.csv')
    # Extract 2-digit year from npxfileid and convert to 4-digit calendar year
    all_npx['year'] = [int(find_between(x, '-', '-')) + 2000 if RepresentsInt(find_between(x, '-', '-'))
                       else np.nan for x in all_npx.npxfileid]
    return all_npx[['cik', 'year']].drop_duplicates(['cik', 'year'])


def _get_prospectus_url(load=True):
    """
    Build an index of all mutual fund prospectus filings (485BPOS / 485APOS) on
    SEC EDGAR for 2003–2021.

    SEC EDGAR publishes a quarterly master.idx file listing every filing in that
    quarter. This function downloads all 76 quarterly index files, concatenates
    them, and filters to the two prospectus form types:
      - 485BPOS: post-effective amendment to a registration statement (effective immediately)
      - 485APOS: post-effective amendment (becomes effective after 60 days)

    Parameters
    ----------
    load : bool
        If True, read the pre-built CSV from processed_data/.
        If False, rebuild from EDGAR and overwrite the CSV.

    Returns
    -------
    DataFrame with columns: CIK, Company Name, Form Type, Date Filed, Filename, url
    """
    if load == False:
        edgar_index = pd.DataFrame()
        for year in map(str, range(2003, 2022)):
            for qrt in ['QTR1', 'QTR2', 'QTR3', 'QTR4']:
                idx = f'https://www.sec.gov/Archives/edgar/full-index/{year}/{qrt}/master.idx'
                page = urllib.request.Request(idx, headers={'User-Agent': os.getenv('SEC_USER_AGENT')})
                # header=5 skips the EDGAR master.idx preamble; row 1 after header is a separator line
                index_file = pd.read_table(urllib.request.urlopen(page), header=5, sep='|', encoding='ISO-8859-1')
                index_file = index_file.iloc[1:]
                index_file['url'] = 'https://www.sec.gov/Archives/' + index_file.Filename
                edgar_index = edgar_index.append(index_file, ignore_index=True)
                print(f'fetched {year} {qrt} — {len(index_file)} rows')
        # Keep only mutual fund prospectus amendments
        edgar_index = edgar_index[edgar_index['Form Type'].isin(['485BPOS', '485APOS'])]
        edgar_index.to_csv('processed_data/prospectus_url.csv', index=False)
    else:
        edgar_index = pd.read_table('processed_data/prospectus_url.csv', sep=',', engine='python')
    return edgar_index


def _parse_prospectus_file(file_name):
    """
    Scan a single downloaded prospectus file for proxy advisor name mentions.

    Searches for name variants to reduce false negatives (e.g. 'glass lewis',
    'glass, lewis', 'glass-lewis' all map to GL=1).

    Parameters
    ----------
    file_name : str
        File name (not full path) of the .txt file in D:\\prospectus\\

    Returns
    -------
    dict with keys: file_name, ISS, GL, EJ (each 0 or 1)
    """
    try:
        text = open(os.path.join(r'D:\prospectus', file_name), encoding='latin-1').read().lower()
        ISS = int('institutional shareholder service' in text or ' iss ' in text)
        GL  = int('glass lewis' in text or 'glass, lewis' in text or 'glass-lewis' in text)
        EJ  = int('egan jones' in text or 'egan-jones' in text)
        return {'file_name': file_name, 'ISS': ISS, 'GL': GL, 'EJ': EJ}
    except Exception as e:
        print(f'ERROR {file_name}: {e}')
        return {'file_name': file_name, 'ISS': None, 'GL': None, 'EJ': None}


def _download_SEC_filing(input):
    """
    Download a single SEC filing to D:\\prospectus\\ and skip if already present.

    Parameters
    ----------
    input : tuple of (url, accession)
        url       : full EDGAR URL of the filing
        accession : accession number used as the local filename (without .txt)
    """
    (url, accession) = input
    dest = os.path.join(r'D:\prospectus', accession + '.txt')
    try:
        if path.exists(dest):
            print(f'skip  {accession} (already exists)')
            return
        opener = urllib.request.URLopener()
        opener.addheader('User-Agent', os.getenv('SEC_USER_AGENT'))
        opener.retrieve(url, dest)
        print(f'saved {accession}')
    except Exception as e:
        print(f'ERROR {accession}: {e}')
        print('+++++++++++ RESTARTING ++++++++++')


def _merge_sample_with_prospectus(sample, prospectus_index):
    """Shared merge logic: restrict EDGAR index to sample CIK x year pairs."""
    prospectus_index['year'] = pd.to_datetime(prospectus_index['Date Filed']).dt.year
    prospectus_index['date_filed'] = pd.to_datetime(prospectus_index['Date Filed'])
    return pd.merge(prospectus_index,
                    sample[['cik', 'year']].drop_duplicates(['cik', 'year']),
                    left_on=['CIK', 'year'], right_on=['cik', 'year'])


def download_prospectus():
    """
    Download all prospectus filings for the sample CIK x year pairs.

    Pipeline:
      1. Load the NPX sample to get the target CIK x year universe.
      2. Load the EDGAR prospectus index (485BPOS / 485APOS filings).
      3. Merge on CIK x year to restrict downloads to the sample only.
      4. Extract the accession number from the EDGAR Filename path (index position 3
         after splitting by '/'), which becomes the local file name.
      5. Download each filing sequentially, skipping files already on disk.
    """
    analysis = _merge_sample_with_prospectus(_define_sample(), _get_prospectus_url())
    # EDGAR Filename format: edgar/data/<CIK>/<accession>.txt — position [3] is the accession number
    analysis['filename'] = analysis['Filename'].str.split('.txt').str[0].str.split('/').str[3]
    for index, row in analysis.iterrows():
        _download_SEC_filing((row.url, row.filename))
        print(f'[{index + 1}/{len(analysis)}] {row.filename}')


def link_prospectus_proxyadvisor():
    """
    Scan downloaded prospectus files and flag which proxy advisors each fund
    references, then save results to processed_data/.

    Pipeline:
      1. Rebuild the same CIK x year sample and EDGAR index used in download_prospectus
         to identify exactly which files belong to the sample.
      2. Extract unique accession numbers from the EDGAR Filename column.
      3. Scan each file in parallel (ThreadPoolExecutor) using _parse_prospectus_file,
         which checks for ISS, Glass Lewis, and Egan-Jones name variants.
      4. Save a flat CSV with one row per file: file_name, ISS, GL, EJ.

    Output
    ------
    processed_data/prospectus_proxyadvisor.csv — columns: file_name, ISS, GL, EJ
    """
    analysis = _merge_sample_with_prospectus(_define_sample(), _get_prospectus_url())
    file_names = analysis['Filename'].str.split('/').str[3].unique().tolist()
    with ThreadPoolExecutor() as pool:
        results = list(tqdm(pool.map(_parse_prospectus_file, file_names), total=len(file_names), desc='parsing'))
    pd.DataFrame(results).to_csv('processed_data/prospectus_proxyadvisor.csv', index=False)


def link_fundmgmt_proxyadvisor():
    """
    Link proxy advisor usage to fund management companies and save the final panel.

    This is the main data construction function. It joins the file-level proxy
    advisor flags (from link_prospectus_proxyadvisor) back to the EDGAR index to
    get CIK x year identifiers, then maps CIK to CRSP management company code
    (mgmt_cd) to produce a mgmt_cd x year panel.

    Pipeline:
      1. Load prospectus_proxyadvisor.csv (file_name, ISS, GL, EJ flags).
      2. Re-build the EDGAR sample index and extract accession numbers to match
         on file_name.
      3. Merge and drop rows where all three advisor flags are null (i.e. files
         that failed to parse in _parse_prospectus_file).
      4. Aggregate to CIK x year: take the max flag across all prospectus filings
         for that fund-year; record the most-cited source URL per advisor.
      5. Join CRSP CIK → mgmt_cd map (from cik_mgmtcd_map) to lift from fund
         level to fund-family level.
      6. Aggregate to mgmt_cd x year: same max-flag and most-cited-URL logic.

    Output
    ------
    link_fundmgmt_proxyadvisor.csv
      columns: mgmt_cd, year, ISS_prospectus, GL_prospectus, EJ_prospectus,
               ISS_source, GL_source, EJ_source
    """
    prospectus_proxyadvisor = pd.read_csv('processed_data/prospectus_proxyadvisor.csv')
    prospectus_proxyadvisor['file_name'] = prospectus_proxyadvisor['file_name'].str.split('.txt').str[0]
    sample = _merge_sample_with_prospectus(_define_sample(), _get_prospectus_url())
    sample['file_name'] = sample['Filename'].str.split('.txt').str[0].str.split('/').str[3]

    analysis = pd.merge(sample, prospectus_proxyadvisor, on='file_name')
    analysis = analysis.dropna(subset=['ISS', 'GL', 'EJ'], how='all')

    # Aggregate to CIK year
    cik_year = pd.DataFrame()
    cik_year['ISS_prospectus'] = analysis.groupby(['cik', 'year']).ISS.max()
    cik_year['GL_prospectus'] = analysis.groupby(['cik', 'year']).GL.max()
    cik_year['EJ_prospectus'] = analysis.groupby(['cik', 'year']).EJ.max()

    cik_year['ISS_source'] = analysis[analysis.ISS == 1].groupby(['cik', 'year']).url.apply(lambda x: x.value_counts().index[0])
    cik_year['GL_source'] = analysis[analysis.GL == 1].groupby(['cik', 'year']).url.apply(lambda x: x.value_counts().index[0])
    cik_year['EJ_source'] = analysis[analysis.EJ == 1].groupby(['cik', 'year']).url.apply(lambda x: x.value_counts().index[0])

    # Aggregate to mgmt_cd
    crsp_map = cik_mgmtcd_map(load=True)
    cik_year = pd.merge(cik_year, crsp_map, on=['cik', 'year']) # get mgmt_cd
    mgmt_year = pd.DataFrame()
    mgmt_year['ISS_prospectus'] = cik_year.groupby(['mgmt_cd', 'year']).ISS_prospectus.max()
    mgmt_year['GL_prospectus'] = cik_year.groupby(['mgmt_cd', 'year']).GL_prospectus.max()
    mgmt_year['EJ_prospectus'] = cik_year.groupby(['mgmt_cd', 'year']).EJ_prospectus.max()
    mgmt_year['ISS_source'] = cik_year[cik_year.ISS_prospectus == 1].groupby(['mgmt_cd', 'year']).ISS_source.apply(lambda x: x.value_counts().index[0])
    mgmt_year['GL_source'] = cik_year[cik_year.GL_prospectus == 1].groupby(['mgmt_cd', 'year']).GL_source.apply(lambda x: x.value_counts().index[0])
    mgmt_year['EJ_source'] = cik_year[cik_year.EJ_prospectus == 1].groupby(['mgmt_cd', 'year']).EJ_source.apply(lambda x: x.value_counts().index[0])
    mgmt_year = mgmt_year.reset_index()
    mgmt_year.to_csv('link_fundmgmt_proxyadvisor.csv', index=False)


def market_share():
    """
    Replicate Figure 3 in the paper: stacked area chart of mutual fund TNA by
    proxy advisor subscription, 2007–2021.

    Reads the mgmt_cd x year panel from link_fundmgmt_proxyadvisor, merges with
    fund TNA (from CRSP via fund_characteristics.csv), and computes the dollar
    value of AUM served by each proxy advisor per year.

    TNA attribution: when a fund family subscribes to multiple proxy advisors,
    its TNA is split equally across all advisors it uses (PA_sum==2 → /2,
    PA_sum==3 → /3). This ensures total attributed TNA equals total market TNA.
    Funds with no proxy advisor subscription (PA_sum==0) are counted as 'None'.

    The y-axis is in trillions of USD (CRSP TNA is in millions, scaled ×1e6
    then ÷1e12). X-axis is restricted to 2007–2021.
    """
    data = pd.read_csv('link_fundmgmt_proxyadvisor.csv')
    analysis = data.drop_duplicates(['mgmt_cd', 'year'])

    fund_characteristics = pd.read_csv('outside_data/fund_characteristics.csv')
    analysis = pd.merge(analysis, fund_characteristics, on=['mgmt_cd', 'year'])
    analysis['tna'] = analysis['tna'] * 1e6  # CRSP in millions
    analysis = analysis.sort_values(['mgmt_cd', 'year'])

    for val in ['ISS_prospectus', 'GL_prospectus', 'EJ_prospectus']: analysis[val] = analysis[val].fillna(0)
    analysis['PA_sum'] = analysis.ISS_prospectus + analysis.GL_prospectus + analysis.EJ_prospectus

    tna = pd.DataFrame()
    tna['ISS'] = analysis[(analysis.ISS_prospectus == 1) & (analysis.PA_sum == 1)].groupby('year').tna.sum() + \
                      analysis[(analysis.ISS_prospectus == 1) & (analysis.PA_sum == 2)].groupby('year').tna.sum()/2 + \
                      analysis[(analysis.ISS_prospectus == 1) & (analysis.PA_sum == 3)].groupby('year').tna.sum()/3

    tna['GL'] = analysis[(analysis.GL_prospectus == 1) & (analysis.PA_sum == 1)].groupby('year').tna.sum() + \
                      analysis[(analysis.GL_prospectus == 1) & (analysis.PA_sum == 2)].groupby('year').tna.sum()/2 + \
                      analysis[(analysis.GL_prospectus == 1) & (analysis.PA_sum == 3)].groupby('year').tna.sum()/3

    tna['EJ'] = analysis[(analysis.EJ_prospectus == 1) & (analysis.PA_sum == 1)].groupby('year').tna.sum() + \
                      analysis[(analysis.EJ_prospectus == 1) & (analysis.PA_sum == 2)].groupby('year').tna.sum()/2 + \
                      analysis[(analysis.EJ_prospectus == 1) & (analysis.PA_sum == 3)].groupby('year').tna.sum()/3

    tna['None'] = analysis[analysis.PA_sum == 0].groupby('year').tna.sum()

    tna = tna.fillna(0)

    plot_data = tna / 1000000000000
    plot_data = plot_data.reset_index()
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.stackplot(plot_data.year.unique(),
                 [plot_data['None'], plot_data['ISS'], plot_data['GL'], plot_data['EJ']]
                 , labels=['None','ISS', 'Glass Lewis', 'Egan Jones'],
                 colors=['silver','cornflowerblue', 'lightsalmon', 'lightgreen']
                 )
    handles, labels = ax.get_legend_handles_labels()
    ax.legend(handles[::-1], labels[::-1], fontsize=22, loc='upper right')
    ax.set_xlim(2007, 2021)
    ax.tick_params(axis='both', labelsize=22)
    ax.set_ylim(0, 55)
    formatter = ticker.FormatStrFormatter('$%1.0ftr')
    Axis.set_major_formatter(ax.yaxis, formatter)
    plt.tight_layout()
    plt.show()
    fig.savefig('market_share.jpg', transparent=True, dpi=300)


if __name__ == '__main__':
    download_prospectus()            # Step 1: download 485BPOS/485APOS filings from EDGAR
    link_prospectus_proxyadvisor()   # Step 2: scan each filing for ISS / GL / EJ mentions
    link_fundmgmt_proxyadvisor()     # Step 3: aggregate to mgmt_cd x year; save link_fundmgmt_proxyadvisor.csv
    # market_share()                 # Step 4 (optional): replicate Figure 3

