import pandas as pd
from add_results_1128 import A
R = {
'E0': "12-12 FUL 0 2 BRE;12-12 IPS 0 3 NEW;12-12 LFC 0 0 LEE;12-12 MCI 3 3 CFC;12-13 ARS 4 1 BOU;12-13 BRI 2 1 EVE;12-13 SUN 2 2 NFO;12-13 COV 0 6 AVL;12-13 CRY 2 1 MUN",
'SP1': "12-07 SEV 6 1 MCF;12-11 ELC 0 0 SEV;12-12 LEV 3 3 ALA;12-12 VIL 2 0 RVC;12-12 MCF 0 6 BAR;12-12 RBB 1 1 RAC;12-13 ATM 2 2 VCF;12-13 DEP 1 1 ATH;12-13 RSO 2 0 GET;12-13 RMA 5 0 OSA",
'D1': "12-06 SVE 5 2 VFB;12-11 HSV 1 3 SCH;12-12 BVB 4 2 FCA;12-12 VFB 2 1 UNI;12-12 KOE 4 1 RBL;12-12 PAD 1 4 SVE;12-12 BMG 2 2 SGE;12-13 M05 1 4 SCF;12-13 TSG 3 1 BMU;12-13 SVW 0 3 LEV",
'I1': "12-07 VEN 2 1 SAS;12-07 FIO 3 1 CAG;12-11 UDI 2 3 FRO;12-12 CAG 0 0 VEN;12-12 LEC 0 1 SAS;12-12 COM 2 1 BFC;12-13 LAZ 2 1 ROM;12-13 INT 3 3 TOR;12-13 PAR 1 0 FIO;12-13 NAP 1 1 ACM",
'F1': "12-11 AUX 1 1 TFC;12-12 PSG 2 0 PAR;12-12 ANG 1 0 RCS;12-12 STB 0 1 EST;12-12 HAC 2 0 MAN;12-12 NIC 1 2 RCL;12-13 FCL 2 0 LIL;12-13 REN 4 2 ASM;12-13 OL 1 2 OLM",
}
for d, s in R.items():
    C = pd.read_csv(f'{d}.csv'); n0 = len(C); new = []
    for g in s.split(';'):
        dt, h, hg, ag, a = g.split()
        new.append(dict(date='2026-' + dt, home=A[d][h], away=A[d][a], hg=int(hg), ag=int(ag)))
    C = pd.concat([C, pd.DataFrame(new)]).drop_duplicates(['date', 'home', 'away']).sort_values('date')
    C.to_csv(f'{d}.csv', index=False); print(d, n0, '->', len(C))
