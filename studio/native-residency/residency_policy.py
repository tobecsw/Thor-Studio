G=1024**3
def budget(mem_total_kib,available_kib,pages,huge_kib,hugetlb_kib,minimum_kib=2500*1024):
 if minimum_kib<2500*1024 or pages!=23040 or huge_kib!=2048 or pages*huge_kib!=hugetlb_kib or mem_total_kib<=hugetlb_kib:raise ValueError('pool topology/guard')
 cap=min(2917,min(mem_total_kib-hugetlb_kib,available_kib-minimum_kib-512*1024)//1024)
 if cap<512:raise ValueError('admission cap below minimum')
 return cap

def guarded_sample(s,admission=False):
 # Samples continuous during active and idle: original RAM time floor represented by low_count.
 sensors=s.get('temps')
 if not isinstance(sensors,dict) or set(sensors)!={'cpu','gpu','tj'} or any(not isinstance(a,list) or not a or any(type(t) is not int or not -30000<=t<(75000 if admission else 85000) for t in a) for a in sensors.values()):return False
 if s.get('pages_total')!=23040 or s.get('swap')!=0:return False
 if type(s.get('pages_free')) is not int or not 0<=s['pages_free']<=23040 or type(s.get('rsvd')) is not int or not 0<=s['rsvd']<=s['pages_free']:return False
 if type(s.get('ram_mib')) is not int or s.get('low_count',3)>=3 or s.get('data_free',0)<8*G or s.get('hd_free',0)<6*G:return False
 if admission and (s['pages_free']!=23040 or s['rsvd']!=0 or s['ram_mib']<3500):return False
 return s.get('real_media_busy') is False and s.get('pico_running') is False and s.get('own_locks') is True

def own_lock_proof(before,after,pid,start,current_start):
 return bool(pid and start and start==current_start and before==after and len(before)==2 and all(owners==(pid,) for _,owners in before))
