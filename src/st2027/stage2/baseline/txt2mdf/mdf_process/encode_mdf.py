field_spec = r"""\lx lexeme ———
\hm homonym number (subscripted)
\lc lexical citation
\ph phonetic [...] (only one for all languages)
\se subentry ———
\ps part of speech ———
\pn part of speech-national language ———
\sn sense number
\gv gloss-vernacular ———
\dv definition-vernacular ———
\ge gloss-English (supplanted by a \de)
\re reverse-English re:1 re:
\we word level gloss-English we: we:
\de definition-English ———
\gn gloss-national language (supplanted by a \dn)
\rn reverse-national language rn: rn:
\wn word level gloss-national language wn: wn:
\dn definition-national language ———
\gr gloss-regional lang. (with \gn) [Regnl: ] [Melayu: ]
\rr reverse-regional lang. (with \rn) rr:[Regnl: ] rr:[Melayu: ]
\wr word-level gloss-regional (with \wn) wr:[Regnl: ] wr:[Melayu: ]
\dr definition-regional lang. (with \dn) [Regnl: ] [Melayu: ]
\lt literal meaning Lit: ‘...’ Lit: ‘...’
\sc scientific name (no label, but text as underlined italics)
\rf reference for example Ref: (only one for all languages)
\xv example sentence-vernacular ———
\xe example sentence-English ———
\xn example sentence-national language ———
\xr example sent.-regional (with \xn) [...]
\xg example sentence-interlinear gloss ***(not supported by MDF)***
\uv usage-vernacular VerUsage: VerUsage:
\ue usage-English Usage:
\un usage-national language Kegunaan:
\ur usage-regional (combines with \un) [...]
\ev encyclopedic-vernacular ——— ———
\ee encyclopedic-English ———
\en encyclopedic-national language ———
\er encyclopedic-regional language [ ] (brackets only)
\ov only (restrictions)-vernacular VerRestrict: VerRestrict:
\oe only (restrictions)-English Restrict:
\on only (restrictions)-national language Terbatas:
\or only (restrictions)-regional (with \on) [ ]
\lf lexical function (\lf label, e.g. ‘Spec’, becomes the label)
\le lexical function-English (combines with \lf)
\ln lexical function-national language (combines with \lf)
\lr lexical function-regional language (combines with \lf)
\sy synonym Syn: Searti:
\an antonym Ant: Lawan:
\mr morphemic representation Morph: Morf:
\cf cross-reference See: Lihatlah:
\ce cross-reference-English gloss (combines with \cf)
\cn cross-reference-national gloss (combines with \cf)
\cr cross-reference-regional gloss (combines with \cf)
\mn main entry form See main entry: Lihatlah kata induk:
\va variant form Variant: Bentuk lain:
\ve variant comment-Engli
\vr variant comment-regional language (...)
\bw borrowed word From: Pinjaman:
\et etymology Etym: Asal:
\eg etymology-gloss (combines with \et)
\es etymology-source (combines with \et)
\ec etymology-comment (combines with \et)
\pd paradigm Prdm: Pola:
\sg singular form Sg: Tunggal:
\pl plural form Pl: Jamak:
\rd reduplication Redup: Redup:
\1s 1st person singular 1s: 1t:
\2s 2nd person singular 2s: 2t:
\3s 3rd person singular 3s: 3t:
\4s singular non-human/non-animate 3sn: 3tn:
\1d 1st person dual 1d: 1d:
\2d 2nd person dual 2d: 2d:
\3d 3rd person dual 3d: 3d:
\4d dual non-human/non-animate 3dn: 3dn:
\1p 1st person plural-general 1p: 1j:
\1e 1st person plural-exclusive 1px: 1j:
\1i 1st person plural-inclusive 1pi: 1j:
\2p 2nd person plural 2p: 2j:
\3p 3rd person plural 3p: 3j:
\4p plural non-human/non-animate 3pn: 3jn:
\tb table ———
\sd semantic domain SD: Golongan:
\is index of semantics Semantics: Kelompok:
\th thesaurus Thes: Keluarga:
\bb bibliographic reference Read: Baca:
\pc picture (...) (parentheses, or a graphic link)
\nt notes-general [Note: ] [Cat: ]
\np notes-phonology [Phon: ] [Fono: ]
\ng notes-grammar [Gram: ] [Tata: ]
\nd notes-discourse [Disc: ] [Wacana: ]
\na notes-anthropology [Anth: ] [Antro: ]
\ns notes-sociolinguistics [Socio: ] [Sosio: ]
\nq notes-questions [Ques: ] [Tanya: ]
\so source [Source: ] [Dari: ]
\st status [Status: ] (only one for all languages)
\dt dates"""

field_spec_splited = ("\none", "none") + tuple(map(lambda r : r.split(), field_spec.split("\n")))
field_idx_dict = {s[0]:i for i, s in enumerate(field_spec_splited)}
def num_classes():
    return len(field_spec_splited)

print (f"total {num_classes()} fields")
