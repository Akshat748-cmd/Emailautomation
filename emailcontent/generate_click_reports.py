import os
import csv
import pandas as pd

print("==================================================")
print("CLEANING ALL INNER NEWLINES FOR STRICT 1-ROW-PER-LINE CSVs")
print("==================================================")

CSV_PATH = 'logs-11310066-1788412334864.csv'

clicks_data = []
with open(CSV_PATH, mode='r', encoding='utf-8', errors='ignore') as f:
    reader = csv.DictReader(f)
    for row in reader:
        st = row.get('st_text', '').strip()
        link = row.get('link', '').strip()
        if st.lower() == 'clicked' and link and link != 'NA':
            clicks_data.append({
                'timestamp_raw': row.get('ts', '').strip(),
                'subject': row.get('sub', '').strip(),
                'email': row.get('email', '').strip().lower(),
                'from_email': row.get('frm', '').strip(),
                'link': link,
                'message_id': row.get('mid', '').strip()
            })

df_clicks = pd.DataFrame(clicks_data)

# Load Master databases
df_law_master = pd.read_excel('campaigns/law_firms/LawFirms_US_Master.xlsx')
df_law_master['email_clean'] = df_law_master['Email'].dropna().astype(str).str.strip().str.lower()
df_law_master = df_law_master.drop(columns=['Email'], errors='ignore').drop_duplicates(subset=['email_clean'])

df_waste_master = pd.read_excel('campaigns/waste_management/USA_Waste_Management_Companies_with_emails.xlsx')
df_waste_master['email_clean'] = df_waste_master['Email'].dropna().astype(str).str.strip().str.lower()
df_waste_master = df_waste_master.drop(columns=['Email'], errors='ignore').drop_duplicates(subset=['email_clean'])

df_drive_master = pd.read_excel('campaigns/driving_schools/master_australia_driving_schools 1.xlsx')
df_drive_master['email_clean'] = df_drive_master['emails'].dropna().astype(str).str.strip().str.lower()
df_drive_master = df_drive_master.drop(columns=['emails'], errors='ignore').drop_duplicates(subset=['email_clean'])

def process_campaign_clicks(df_subset, df_master, campaign_name):
    if df_subset.empty:
        return pd.DataFrame(columns=['Email', 'Total_Clicks', 'Campaign_Subject', 'First_Click_Time', 'Latest_Click_Time', 'Links_Clicked'])

    grouped = df_subset.groupby('email')
    records = []
    
    for email, group in grouped:
        timestamps = group['timestamp_raw'].tolist()
        links = list(dict.fromkeys(group['link'].tolist()))
        subjects = list(dict.fromkeys(group['subject'].tolist()))
        
        records.append({
            'Email': email,
            'Total_Clicks': len(group),
            'Campaign_Subject': " | ".join(subjects),
            'First_Click_Time': timestamps[-1] if timestamps else '',
            'Latest_Click_Time': timestamps[0] if timestamps else '',
            'Links_Clicked': " ; ".join(links),
        })
    
    df_agg = pd.DataFrame(records).sort_values(by='Total_Clicks', ascending=False)
    
    if not df_master.empty:
        merged = pd.merge(df_agg, df_master, left_on='Email', right_on='email_clean', how='left')
        merged.drop(columns=['email_clean'], inplace=True, errors='ignore')
    else:
        merged = df_agg
        
    # Clean all string columns from newlines to prevent multi-line rows in CSV
    for col in merged.select_dtypes(include=['object']).columns:
        merged[col] = merged[col].astype(str).str.replace('\r\n', ' ').str.replace('\n', ' ').str.replace('\r', ' ')
        merged[col] = merged[col].replace('nan', '')
        
    return merged

df_law_final = process_campaign_clicks(
    df_clicks[df_clicks['subject'].str.contains('Law Firm', case=False, na=False)],
    df_law_master,
    'Law Firms'
)

df_waste_final = process_campaign_clicks(
    df_clicks[df_clicks['subject'].str.contains('Hello from Appic', case=False, na=False) | df_clicks['subject'].str.contains('Waste', case=False, na=False)],
    df_waste_master,
    'Waste Management'
)

df_driving_final = process_campaign_clicks(
    df_clicks[df_clicks['subject'].str.contains('driving', case=False, na=False) | df_clicks['subject'].str.contains('built', case=False, na=False)],
    df_drive_master,
    'Driving Schools'
)

out_dir = 'clicked_reports'
os.makedirs(out_dir, exist_ok=True)

# Save
df_law_final.to_excel(os.path.join(out_dir, 'law_firms_clicks.xlsx'), index=False)
df_law_final.to_csv(os.path.join(out_dir, 'law_firms_clicks.csv'), index=False, encoding='utf-8-sig')

df_waste_final.to_excel(os.path.join(out_dir, 'waste_management_clicks.xlsx'), index=False)
df_waste_final.to_csv(os.path.join(out_dir, 'waste_management_clicks.csv'), index=False, encoding='utf-8-sig')

df_driving_final.to_excel(os.path.join(out_dir, 'driving_schools_clicks.xlsx'), index=False)
df_driving_final.to_csv(os.path.join(out_dir, 'driving_schools_clicks.csv'), index=False, encoding='utf-8-sig')

print(f"Law Firms Lines: {len(df_law_final)} rows")
print(f"Waste Management Lines: {len(df_waste_final)} rows")
print(f"Driving Schools Lines: {len(df_driving_final)} rows")
