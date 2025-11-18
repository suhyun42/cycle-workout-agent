import re
import csv
import requests
from io import BytesIO
import pdfplumber

PDF_URL = "https://www.equinox.com/groupfitness/classes/download/723/pdf"

print("Downloading PDF...")
resp = requests.get(PDF_URL)
resp.raise_for_status()

print("Extracting text from PDF...")
with pdfplumber.open(BytesIO(resp.content)) as pdf:
    text = ""
    for page in pdf.pages:
        page_text = page.extract_text()
        if page_text:
            text += page_text + "\n"

print("Parsing schedule...")

# Find all day sections
days = ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"]
schedule_rows = []

# Class descriptions dictionary
class_descriptions = {
    "Anthem Ride": "All music, no metrics cycling ride focused on vibe and flow",
    "Beats Ride": "Rhythmic cycling class using playlists to build cardio strength and endurance",
    "Precision Run + Strength": "Track and field circuit with running intervals and conditioning drills",
    "Precision Run": "Interval-based treadmill running workout with varied inclines and speeds",
    "Precision Walk: Elevate": "Treadmill climbing workout across a variety of inclines",
    "Power Vinyasa": "Strength-focused vinyasa yoga with postures designed to build power",
    "Slow Flow Yoga": "Mellow vinyasa with deliberate postures and transitions",
    "Vinyasa Yoga": "Flowing yoga practice linking movement and breath",
    "Athletic Conditioning": "High energy full body workout for strength, endurance, and agility",
    "MetCon Monday": "Metabolic conditioning workout taxing all three energy systems",
    "MetCon3": "Three rounds of metabolic conditioning exercises",
    "Ropes and Rowers": "Full-body circuit of rowing, ropes, and strength stations",
    "Stacked": "Stacked exercises to increase endurance, strength, and power",
    "Barre": "Rhythmic barre class using contemporary exercises",
    "True Barre": "Authentic barre exercises rooted in dance technique",
    "True Barre: Bala Bangle": "Barre with Bala Bangles and light dumbbells",
    "Pilates Fusion": "Classic and contemporary Pilates sequences",
    "Pilates Mat": "Mat exercises rooted in Joseph Pilates' method",
    "Pilates Rise": "Progressive Pilates that starts classical then intensifies",
    "Pilates at the Barre": "Pilates with anchored resistance bands at the barre",
    "Rounds: Bags and Mitts": "Boxing drills rotating between bag and mitt stations",
    "Rounds: Boxing": "Boxing technique, combinations, and heavy-bag conditioning",
    "Athletic Stretch": "Recovery-focused stretching for posture and flexibility",
    "Sonic Meditation": "Sound-based meditation with instruments and guided practice",
    "Barefoot Sculpt": "Low impact workout blending Pilates, barre, and light weights",
    "Cardio Sculpt": "Moderate intensity sculpting with light weights and cardio drills",
    "Rhythmic Sculpt": "Music-driven sculpt workout in steady, low-impact motion",
    "Best Butt Ever": "Lower-body strength targeting glutes and legs",
    "Limited Series: Stronger Women": "Strength program with heavier weights for women",
    "Stronger": "Heavy-weight strength class challenging every muscle group"
}

def normalize_class_name(name):
    """Remove modifiers for description matching"""
    return name.replace("(Heated)", "").replace("(L2)", "").replace("®", "").strip()

for day in days:
    # Find the section for this day
    day_start = text.find(day)
    if day_start == -1:
        continue
    
    # Find where next day starts (or end of schedule)
    next_day_start = len(text)
    for next_day in days:
        pos = text.find(next_day, day_start + 1)
        if pos != -1 and pos < next_day_start:
            next_day_start = pos
    
    # Also check for "UNION STREET" which marks end of schedule
    union_pos = text.find("UNION STREET", day_start)
    if union_pos != -1 and union_pos < next_day_start:
        next_day_start = union_pos
    
    day_section = text[day_start:next_day_start]
    
    # Pattern to match: "6:00-6:45 Class NameYS * Instructor Name"
    pattern = r'(\d{1,2}:\d{2})-(\d{1,2}:\d{2})\s+(.+?)(YS|MS|CS|TR)\s+\*\s+([^\d]+?)(?=\d{1,2}:\d{2}-|$)'
    
    matches = re.finditer(pattern, day_section, re.DOTALL)
    
    for match in matches:
        start_time = match.group(1).strip()
        end_time = match.group(2).strip()
        class_name = match.group(3).strip()
        studio = match.group(4).strip()
        instructor = match.group(5).strip()
        
        # Clean up class name and instructor
        class_name = ' '.join(class_name.split())
        instructor = ' '.join(instructor.split())
        
        # Get description
        normalized_name = normalize_class_name(class_name)
        description = class_descriptions.get(normalized_name, "")
        
        # Format day name
        day_formatted = day.capitalize()
        
        schedule_rows.append({
            'day': day_formatted,
            'start_time': start_time,
            'end_time': end_time,
            'class_name': class_name,
            'instructor': instructor,
            'description': description
        })

# Sort by day of week order, then by time
day_order = {
    'Monday': 0,
    'Tuesday': 1,
    'Wednesday': 2,
    'Thursday': 3,
    'Friday': 4,
    'Saturday': 5,
    'Sunday': 6
}

def time_to_minutes(time_str):
    try:
        parts = time_str.split(':')
        hours = int(parts[0])
        minutes = int(parts[1])
        return hours * 60 + minutes
    except:
        return 0

schedule_rows.sort(key=lambda x: (day_order.get(x['day'], 7), time_to_minutes(x['start_time'])))

# Write to CSV
output_file = "equinox_schedule.csv"
with open(output_file, 'w', newline='', encoding='utf-8') as f:
    writer = csv.DictWriter(f, fieldnames=['day', 'start_time', 'end_time', 'class_name', 'instructor', 'description'])
    writer.writeheader()
    writer.writerows(schedule_rows)

print(f"\n✅ Successfully created {output_file} with {len(schedule_rows)} classes!")

# Print summary
print("\nClasses per day:")
for day_name in ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']:
    day_classes = [r for r in schedule_rows if r['day'] == day_name]
    print(f"  {day_name}: {len(day_classes)} classes")



print(f"\n✅ CSV saved as: {output_file}")