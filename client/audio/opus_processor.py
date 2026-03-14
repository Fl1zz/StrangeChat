# В самом начале файла должно быть:
import numpy as np
import threading
import queue
import time
import warnings
warnings.filterwarnings('ignore')

# НИКАКОГО ИМПОРТА opuslib!

OPUS_AVAILABLE = False
