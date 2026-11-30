import zipfile,re,html
def read(path,sheet):
    z=zipfile.ZipFile(path)
    ss=[]
    if 'xl/sharedStrings.xml' in z.namelist():
        for si in re.findall(r'<si>(.*?)</si>',z.read('xl/sharedStrings.xml').decode(),re.S):
            ss.append(html.unescape(''.join(re.findall(r'<t[^>]*>(.*?)</t>',si,re.S))))
    x=z.read(f'xl/worksheets/sheet{sheet}.xml').decode()
    rows=[]
    for row in re.findall(r'<row[^>]*>(.*?)</row>',x,re.S):
        out={}
        for m in re.finditer(r'<c r="([A-Z]+)\d+"([^>]*?)(?:/>|>(.*?)</c>)',row,re.S):
            col,attrs,body=m.groups();body=body or ''
            v=re.search(r'<v>(.*?)</v>',body);t=re.search(r't="(\w+)"',attrs)
            if t and t.group(1)=='s' and v: val=ss[int(v.group(1))]
            elif t and t.group(1)=='inlineStr': val=html.unescape(''.join(re.findall(r'<t[^>]*>(.*?)</t>',body)))
            else: val=v.group(1) if v else None
            out[col]=val
        rows.append(out)
    return rows
