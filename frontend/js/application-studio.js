/* Application Studio: deterministic draft preparation. No input leaves this module. */
const applicationStudio = (() => {
  const clean = (value, limit) => String(value ?? '').normalize('NFKC')
    .replace(/[\u0000-\u001f\u007f-\u009f\u202a-\u202e\u2066-\u2069]/g, ' ').trim().slice(0, limit);
  const split = (value, separator) => {
    const map = new Map();
    for (const entry of String(value ?? '').slice(0, 5000).split(separator)) {
      const label = clean(entry, 300);
      if (label && !map.has(label.toLowerCase())) map.set(label.toLowerCase(), label);
      if (map.size === 30) break;
    }
    return [...map.values()];
  };
  const key = s => s.toLowerCase();
  const aliases = new Map([['python3','python'],['python 3','python'],
    ['react.js','react'],['reactjs','react'],['fast api','fastapi'],
    ['structured query language','sql'],['git version control','git'],
    ['docker containers','docker'],['ml','machine learning']]);
  const skillKey = s => aliases.get(key(s)) || key(s);
  function prepare(fields) {
    const name = clean(fields.name, 100), title = clean(fields.title, 150), company = clean(fields.company, 150);
    const contact = clean(fields.contact, 220);
    const stated = split(fields.skills, /[,;\r\n]+/);
    const needed = split(fields.requirements, /[,;\r\n]+/);
    const experience = split(fields.experience, /[\r\n]+/);
    const education = split(fields.education, /[\r\n]+/);
    if (!name || !title || !company || !needed.length || !stated.length) {
      throw new Error('Enter your name, skills, and at least one required skill for the posting.');
    }
    const needSet = new Set(needed.map(skillKey)), skillSet = new Set(stated.map(skillKey));
    const distinct = labels => [...new Map(labels.slice().reverse().map(s=>[skillKey(s),s])).values()].reverse();
    const matched = distinct(stated.filter(s => needSet.has(skillKey(s))));
    const missing = distinct(needed.filter(s => !skillSet.has(skillKey(s))));
    const priority = matched.map(s => new RegExp('(?:^|[^a-z0-9+#])' +
      key(s).replace(/[.*+?^$${}()|[\]\\]/g, '\\$&') + '(?:$|[^a-z0-9+#])'));
    const score = line => priority.filter(pattern => pattern.test(key(line))).length;
    const ranked = experience.slice().sort((a,b) => score(b)-score(a));
    const sections = [[name], ...(contact ? [[contact]] : []),
      ['SKILLS', ...matched, ...stated.filter(s => !needSet.has(skillKey(s)))],
      ...(ranked.length ? [['EXPERIENCE & PROJECTS', ...ranked]] : []),
      ...(education.length ? [['EDUCATION', ...education]] : [])];
    const resume = sections.map(group => group.join('\n')).join('\n\n');
    const email = ['Subject: Application for ' + title, '', 'Hello ' + company + ' hiring team,', '',
      'I would like to apply for the ' + title + ' role.',
      ...(matched.length ? ['My relevant skills include ' + matched.slice(0, 5).join(', ') + '.'] : []),
      'Please find my résumé attached for your review.', '', 'Thank you,', name].join('\n');
    return {sections, resume, email, matched, missing, required: needSet.size};
  }
  function postingURL(value) {
    try {
      const u = new URL(value);
      return u.protocol === 'https:' && !u.username && !u.password ? u.href : null;
    } catch { return null; }
  }

  // Minimal standards-based Word package: uncompressed ZIP, one text column.
  const encode = text => new TextEncoder().encode(text);
  const xml = text => text.replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;', "'":'&apos;'})[c]);
  function crc(bytes) {
    let value = -1;
    for (const byte of bytes) {
      value ^= byte;
      for (let b=0; b<8; b++) value = (value >>> 1) ^ (0xedb88320 & -(value & 1));
    }
    return (value ^ -1) >>> 0;
  }
  function zip(files) {
    const parts=[], directory=[];
    let offset=0, dirSize=0;
    const header=(size, signature) => {
      const bytes=new Uint8Array(size), v=new DataView(bytes.buffer);
      v.setUint32(0, signature, true);
      return [bytes, (o,x)=>v.setUint16(o,x,true), (o,x)=>v.setUint32(o,x,true)];
    };
    for (const [path, text] of files) {
      const name=encode(path), body=encode(text), sum=crc(body);
      const [local,l2,l4]=header(30,0x04034b50);
      l2(4,20); l2(12,33); l4(14,sum); l4(18,body.length); l4(22,body.length); l2(26,name.length);
      const [central,c2,c4]=header(46,0x02014b50);
      c2(4,20); c2(6,20); c2(14,33); c4(16,sum); c4(20,body.length); c4(24,body.length);
      c2(28,name.length); c4(42,offset);
      parts.push(local,name,body);
      directory.push(central,name);
      offset+=local.length+name.length+body.length;
      dirSize+=central.length+name.length;
    }
    const [end,e2,e4]=header(22,0x06054b50);
    e2(8,files.length); e2(10,files.length); e4(12,dirSize); e4(16,offset);
    return new Blob([...parts,...directory,end], {type:'application/vnd.openxmlformats-officedocument.wordprocessingml.document'});
  }
  function docx(sections) {
    const paragraph=(line,bold)=>'<w:p><w:r>'+(bold?'<w:rPr><w:b/></w:rPr>':'')+
      '<w:t xml:space="preserve">'+xml(line)+'</w:t></w:r></w:p>';
    return zip([
      ['[Content_Types].xml','<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>'],
      ['_rels/.rels','<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>'],
      ['word/document.xml','<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'+
        sections.map((group,i)=>group.map((line,j)=>paragraph(line,j===0&&(i===0||group.length>1))).join('')).join('<w:p/>')+
        '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1080" w:right="1080" w:bottom="1080" w:left="1080"/></w:sectPr></w:body></w:document>']
    ]);
  }
  return {prepare, postingURL, docx};
})();
if (typeof module !== 'undefined') module.exports = applicationStudio;
