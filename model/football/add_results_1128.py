"""Add league results from 20 Oct to 28 Nov 2026 (from the live scores feed) to the recent CSVs."""
import pandas as pd

A = {
 'E0': {'ARS': 'Arsenal', 'AVL': 'Aston Villa', 'BOU': 'AFC Bournemouth', 'BRE': 'Brentford', 'BRI': 'Brighton & Hove Albion',
        'CFC': 'Chelsea', 'COV': 'Coventry City', 'CRY': 'Crystal Palace', 'EVE': 'Everton', 'FUL': 'Fulham', 'HUL': 'Hull City',
        'IPS': 'Ipswich Town', 'LEE': 'Leeds United', 'LFC': 'Liverpool', 'MCI': 'Manchester City', 'MUN': 'Manchester United',
        'NEW': 'Newcastle United', 'NFO': 'Nottingham Forest', 'SUN': 'Sunderland', 'TOT': 'Tottenham Hotspur'},
 'SP1': {'ATH': 'Athletic Club', 'ATM': 'Atlético Madrid', 'RCC': 'Celta de Vigo', 'ALA': 'Deportivo Alavés', 'DEP': 'Deportivo La Coruña',
         'ELC': 'Elche', 'ESP': 'Espanyol', 'BAR': 'FC Barcelona', 'GET': 'Getafe', 'LEV': 'Levante', 'MCF': 'Málaga', 'OSA': 'Osasuna',
         'RAC': 'Racing Santander', 'RVC': 'Rayo Vallecano', 'RBB': 'Real Betis', 'RMA': 'Real Madrid', 'RSO': 'Real Sociedad',
         'SEV': 'Sevilla', 'VCF': 'Valencia', 'VIL': 'Villarreal'},
 'D1': {'LEV': 'Bayer 04 Leverkusen', 'BVB': 'Borussia Dortmund', 'BMG': 'Borussia Mönchengladbach', 'SGE': 'Eintracht Frankfurt',
        'SVE': 'Elversberg', 'FCA': 'FC Augsburg', 'BMU': 'FC Bayern München', 'KOE': 'FC Köln', 'UNI': 'FC Union Berlin',
        'M05': 'FSV Mainz 05', 'HSV': 'Hamburger SV', 'PAD': 'Paderborn', 'RBL': 'RB Leipzig', 'SCF': 'SC Freiburg',
        'SCH': 'Schalke 04', 'TSG': 'TSG Hoffenheim', 'VFB': 'VfB Stuttgart', 'SVW': 'Werder Bremen'},
 'I1': {'ACM': 'AC Milan', 'ATA': 'Atalanta', 'BFC': 'Bologna', 'CAG': 'Cagliari', 'COM': 'Como', 'FIO': 'Fiorentina', 'FRO': 'Frosinone',
        'GEN': 'Genoa', 'INT': 'Inter', 'JUV': 'Juventus', 'LAZ': 'Lazio', 'LEC': 'Lecce', 'MON': 'Monza', 'NAP': 'Napoli', 'PAR': 'Parma',
        'ROM': 'Roma', 'SAS': 'Sassuolo', 'TOR': 'Torino', 'UDI': 'Udinese', 'VEN': 'Venezia'},
 'F1': {'ANG': 'Angers SCO', 'AUX': 'Auxerre', 'STB': 'Brest', 'LIL': 'LOSC Lille', 'HAC': 'Le Havre', 'MAN': 'Le Mans', 'RCL': 'Lens',
        'FCL': 'Lorient', 'ASM': 'Monaco', 'NIC': 'Nice', 'OL': 'Olympique Lyonnais', 'OLM': 'Olympique Marseille', 'PAR': 'Paris',
        'PSG': 'Paris Saint Germain', 'REN': 'Rennes', 'RCS': 'Strasbourg', 'TFC': 'Toulouse', 'EST': 'Troyes'},
}

R = {
 'E0': """10-23 IPS 1 1 NFO;10-24 AVL 2 1 MCI;10-24 ARS 2 0 EVE;10-24 COV 0 1 FUL;10-24 CFC 0 2 TOT;10-25 CRY 0 2 NEW;10-25 HUL 1 1 BRE;
 10-25 LFC 2 0 BRI;10-25 MUN 0 3 BOU;10-25 SUN 0 0 LEE;
 10-31 MCI 0 1 BRI;10-31 AVL 1 1 FUL;10-31 BOU 2 0 LEE;10-31 CFC 2 0 MUN;10-31 COV 3 1 SUN;10-31 TOT 2 0 CRY;10-31 HUL 2 2 IPS;
 10-31 BRE 2 0 NFO;11-01 LFC 0 1 ARS;11-02 NEW 0 1 EVE;
 11-06 EVE 3 1 COV;11-07 LEE 1 0 TOT;11-07 ARS 1 0 HUL;11-07 FUL 1 1 NEW;11-07 NFO 3 1 MCI;11-08 BRI 2 0 BRE;11-08 CRY 1 3 LFC;
 11-08 IPS 1 2 BOU;11-08 SUN 1 0 CFC;11-08 MUN 4 4 AVL;
 11-21 MCI 1 1 FUL;11-21 AVL 0 0 SUN;11-21 BOU 2 0 NFO;11-21 CFC 1 4 LEE;11-21 COV 3 2 CRY;11-21 TOT 2 0 IPS;11-21 NEW 2 2 ARS;
 11-22 HUL 2 0 BRI;11-22 LFC 4 0 MUN;11-23 BRE 4 0 EVE;11-27 NFO 3 2 CFC""",
 'SP1': """10-23 ALA 1 1 MCF;10-24 RAC 2 1 ESP;10-24 VCF 1 2 VIL;10-24 ATM 1 0 DEP;10-24 RVC 0 3 ELC;10-25 BAR 1 2 RMA;10-25 RCC 0 0 RBB;
 10-25 RSO 2 1 LEV;10-25 ATH 4 0 GET;10-26 SEV 2 0 OSA;
 10-30 VIL 0 1 ESP;10-31 LEV 0 2 ATM;10-31 RBB 2 1 MCF;10-31 BAR 6 1 ALA;10-31 RVC 3 0 RCC;11-01 ELC 0 1 VCF;11-01 RAC 0 3 RMA;
 11-01 ATH 2 1 RSO;11-01 GET 3 1 SEV;11-02 DEP 2 1 OSA;
 11-06 SEV 0 0 ALA;11-07 MCF 1 2 RAC;11-07 ESP 0 0 DEP;11-07 OSA 1 1 ATH;11-07 VCF 0 3 RMA;11-08 ELC 0 2 RBB;11-08 RSO 1 0 RVC;
 11-08 RCC 0 0 LEV;11-08 VIL 2 0 GET;11-08 ATM 1 2 BAR;
 11-20 ATH 0 1 ESP;11-21 ALA 3 1 DEP;11-21 RVC 0 1 VCF;11-21 SEV 1 1 RBB;11-21 RMA 2 1 RCC;11-22 BAR 3 2 VIL;11-22 RAC 3 2 RSO;
 11-22 OSA 1 0 MCF;11-22 GET 0 3 ATM;11-23 LEV 1 1 ELC;11-27 LEV 1 3 RAC;11-28 RBB 0 1 RVC""",
 'D1': """10-23 VFB 2 3 BMG;10-24 RBL 4 0 SVE;10-24 M05 2 3 SVW;10-24 PAD 1 0 HSV;10-24 BVB 1 0 SGE;10-24 FCA 1 1 UNI;10-24 KOE 0 0 SCH;
 10-25 TSG 3 0 LEV;10-25 SCF 1 3 BMU;
 10-30 SVE 4 1 M05;10-31 LEV 2 4 VFB;10-31 SCH 0 2 RBL;10-31 FCA 1 2 SCF;10-31 BMU 2 2 BVB;10-31 SVW 2 0 TSG;10-31 BMG 0 0 PAD;
 11-01 SGE 3 1 HSV;11-01 UNI 1 1 KOE;
 11-06 HSV 3 1 BMG;11-07 BVB 2 1 SVE;11-07 RBL 5 2 FCA;11-07 M05 1 2 BMU;11-07 PAD 2 2 SGE;11-07 VFB 1 0 SVW;11-08 KOE 1 2 LEV;
 11-08 SCF 2 0 UNI;11-08 TSG 2 1 SCH;
 11-20 BMU 1 1 KOE;11-21 LEV 4 0 PAD;11-21 SGE 1 0 TSG;11-21 UNI 1 5 RBL;11-21 BMG 0 1 BVB;11-21 SVE 0 1 SCF;11-21 SCH 0 0 VFB;
 11-22 FCA 3 1 M05;11-22 SVW 4 0 HSV;
 11-27 SVW 3 3 BMG;11-28 M05 2 1 UNI;11-28 HSV 0 0 BMU;11-28 KOE 5 0 SVE;11-28 PAD 8 1 SCH""",
 'I1': """10-23 TOR 3 2 MON;10-24 COM 2 0 SAS;10-24 LAZ 2 1 PAR;10-24 NAP 3 3 ROM;10-24 CAG 0 2 BFC;10-25 LEC 0 2 JUV;10-25 GEN 1 0 VEN;
 10-25 UDI 0 2 ACM;10-25 INT 2 1 FIO;10-25 ATA 4 4 FRO;
 10-27 TOR 1 3 COM;10-27 SAS 2 6 LAZ;10-27 ROM 4 2 CAG;10-28 MON 1 4 NAP;10-28 GEN 2 0 JUV;10-28 ACM 2 4 BFC;10-28 VEN 0 2 INT;
 10-28 PAR 0 0 UDI;10-29 FIO 2 2 ATA;10-29 FRO 5 1 LEC;
 10-31 UDI 2 5 ROM;10-31 BFC 2 1 MON;10-31 ACM 3 1 INT;11-01 COM 1 0 VEN;11-01 LAZ 2 1 CAG;11-01 JUV 2 0 NAP;11-01 LEC 1 2 GEN;
 11-01 FRO 2 0 TOR;11-02 SAS 2 4 FIO;11-02 ATA 0 3 PAR;
 11-06 VEN 2 1 UDI;11-07 CAG 1 0 FRO;11-07 TOR 1 1 LEC;11-07 PAR 1 2 BFC;11-07 ROM 3 0 SAS;11-08 NAP 1 1 LAZ;11-08 GEN 1 2 ACM;
 11-08 MON 0 1 ATA;11-08 INT 2 0 COM;11-08 FIO 2 2 JUV;
 11-21 COM 2 0 CAG;11-21 LAZ 3 0 LEC;11-21 PAR 1 5 ROM;11-21 NAP 1 0 TOR;11-22 JUV 4 0 VEN;11-22 BFC 1 1 UDI;11-22 SAS 0 2 GEN;
 11-22 ACM 5 1 FRO;11-22 ATA 4 4 INT;11-23 MON 3 0 FIO;11-27 VEN 0 0 BFC;11-28 FRO 3 0 PAR""",
 'F1': """10-23 STB 1 2 NIC;10-24 RCL 2 1 PAR;10-25 ASM 1 1 LIL;10-25 TFC 0 0 EST;10-25 OLM 4 3 HAC;10-25 REN 3 0 RCS;10-25 AUX 1 1 MAN;
 10-25 ANG 0 0 FCL;10-26 PSG 2 0 OL;
 10-30 HAC 1 5 PSG;10-30 LIL 1 0 RCL;10-30 NIC 5 2 REN;10-31 EST 2 0 MAN;11-01 PAR 3 1 ASM;11-01 OLM 2 0 TFC;11-01 RCS 5 1 AUX;
 11-01 OL 2 0 ANG;11-02 FCL 0 2 STB;
 11-06 TFC 3 1 RCS;11-07 AUX 0 1 PAR;11-07 PSG 1 0 EST;11-08 REN 1 2 LIL;11-08 ANG 0 2 NIC;11-08 STB 2 0 OL;11-08 HAC 0 2 FCL;
 11-08 MAN 1 1 ASM;11-08 RCL 1 2 OLM;
 11-20 EST 3 1 HAC;11-21 NIC 2 3 PSG;11-21 RCL 1 1 TFC;11-21 LIL 0 1 OL;11-21 ASM 1 1 AUX;11-21 RCS 0 1 STB;11-22 PAR 4 0 ANG;
 11-22 FCL 1 1 REN;11-22 OLM 2 3 MAN;11-27 STB 1 0 PAR""",
}

if __name__ == '__main__':
    import sys
    for d, s in R.items():
        C = pd.read_csv(f'{d}.csv'); n0 = len(C); new = []
        for g in s.replace('\n', ' ').split(';'):
            dt, h, hg, ag, a = g.split()
            new.append(dict(date='2026-' + dt, home=A[d][h], away=A[d][a], hg=int(hg), ag=int(ag)))
        C = pd.concat([C, pd.DataFrame(new)]).drop_duplicates(['date', 'home', 'away']).sort_values('date')
        C.to_csv(f'{d}.csv', index=False); print(d, n0, '->', len(C))
