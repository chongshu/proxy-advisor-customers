import os
import os.path as path
from dotenv import load_dotenv
load_dotenv()
import numpy as np
import matplotlib.pyplot as plt
from matplotlib import rc
import wrds
import pandas as pd
import urllib
import multiprocessing
import warnings
from tqdm import tqdm
warnings.filterwarnings("ignore")
from concurrent.futures import ThreadPoolExecutor
import matplotlib.ticker as ticker
from matplotlib.axis import Axis

rc('font', **{'family': 'serif', 'serif': ['Georgia']})

pd.set_option('display.max_columns', 100)
pd.set_option('display.width', 1000)
