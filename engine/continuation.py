"""Optional explicit link for an interrupted capture of the same table."""
import re
from datetime import datetime

def previous(folder):
    path=folder/'continued-from.txt'
    if not path.exists():return None,0
    name=path.read_text('utf8').strip()
    if not re.fullmatch(r'\d{8}-\d{6}-\d{6}',name):return None,0
    fmt='%Y%m%d-%H%M%S-%f'
    offset=(datetime.strptime(folder.name,fmt)-datetime.strptime(name,fmt)).total_seconds()
    older=folder.parent/name
    if offset<=0 or not older.is_dir():return None,0
    return older,offset
