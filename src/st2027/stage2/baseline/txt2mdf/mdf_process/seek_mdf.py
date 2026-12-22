from mdf_process import encode_mdf
import re
import os, sys, json
from search_util.seek import index_with_sub

EXTENSION_MARGIN_ON_ALIGN_FAILURE = 120
#Tolerable alignment gaps, as defined in allowance modele
GAP_ALLOWANCE_SCHED = ((1, 1, 3, 5), (2, 1, 4, 3), (64, 0, 12, 1))
INITIAL_SEARCH_LEN = 4096
SPAN_START_MARGIN = 128
CHECK_MDF_VERBOSE = False

def collect_mdf_records(mdf_file):
  out = []
  field_idx = None
  field_kw = None
  for l in mdf_file.readlines():
      if l. startswith('\\'): #otherwise prev. field continues
          a = l.strip().split(' ', 1)
          try:
            field_idx = encode_mdf.field_idx_dict[a[0]]
            field_kw = a[0]
          except:
            print("Unknown field: " + a[0])
            field_idx = None
            field_kw = None
      else:
            a = [field_kw, l.strip()]
      if len(a) < 2 or not a[1]:
          continue
      if field_idx == None:
          continue
      out.append(a)
  return out

#List of allowed matches for dictionary text against mdf field content
#  (regexp for dictionary text,
#   substring for mdf field (may be empty),
#   eligible field tags list [not implemented yet])
subst = [
  (r'\bI\b', '\b1\b', {'hm'}),
  (r'\s+', ' ', {}),
  (r'[{^_}]', '', {}),#tex subscripts and superscripts
  (r'-\s*\n\s*', '', {}), #hyphen
  (r'(?<=-)\s*\n\s*', '', {}), #hyphen (retained)
  (r'(?<=-)</[-a-zA-Z0-9 ]*>\s*\n\s*<[-a-zA-Z0-9/ ]*>', '', {}), #hyphen before a closing tag then tag reopens
  (r'-</[-a-zA-Z0-9 ]*>\s*\n\s*<[-a-zA-Z0-9/ ]*>', '', {}), #hyphen before a closing tag then tag reopens (retained)
  (r'\s*\n\s*', ' ', {}),
  (r'<[-a-zA-Z0-9/ ]*>', '', {}), #tags
  (r';', ' ;', {}),
  (r'\bII\b', 2, {'hm'}),
  (r'\bIII\b', 3, {'hm'}),
  (r'\bIV\b', 4, {'hm'}),
  (r'\bV\b', 5, {'hm'}),
  (r'(?<=\d) +', '', {'sn'}), 
  ('', r'‖ ', {})
]

def rule_relevance(rule, rule_text, window_text, *, source, char_span):
    #default
    return 1.0

subst_comp = [(re.compile(r[0]), str(r[1])) for r in subst];

field_span_cache = {}

def check_mdf(records):
  out=[]
  for rec, next in zip(records, records[1:] + [("xxx","")]):
    if next[0] == rec[0]:
      if next[1] == rec[1]:
        if CHECK_MDF_VERBOSE:
            print ("Duplicate", next[0], "record")
      elif rec[0]=="\\lx":
        if CHECK_MDF_VERBOSE:
            print ("Subsequent",  next[0], "records")
    else:
        out.append(rec)
  return out

def mutex_field(t):
  return t not in [ "\\mn" ]

def read_field_spans(text, reference):
  misalignment_log = open(os.path.basename(reference) + "_misalignment.log", 'w')
  num_misalignments = 0
  mdf_file = open(reference)
  line_search_start = 0
  line = text
  field_spans = []
  search_len = INITIAL_SEARCH_LEN
  field_span_cache[reference] = field_spans
  mdf_records = collect_mdf_records(mdf_file)

  mask = [True]*len(line)
  mdf_records = check_mdf(mdf_records)
  #let longer spans go for alignment forst
  sort_splits(mdf_records, lambda a : a[0]=='\\lx', lambda a : - len(a[1]))
  for a in mdf_records:
    field_idx = encode_mdf.field_idx_dict[a[0]]
    try:
        (idx, eidx, frag_len) = index_with_sub (a[1], line, line_search_start, subst_comp, search_len, GAP_ALLOWANCE_SCHED, mask if mutex_field(a[0])else None)
        print ("OK", "(", idx-line_search_start, "): ", a, 'in', line[line_search_start:line_search_start+120], file=misalignment_log)
        for i in range(idx, eidx):
            mask[i]=False
              
        #alignment goes well so reset to normal search length
        search_len = INITIAL_SEARCH_LEN
        field_spans.append((idx, eidx, field_idx, a))
        if a[0] == '\\lx':
            #advance search start for next dictionary entry  starts
            line_search_start = max(idx - 1, 0)

    except ValueError as ex:
        print ("Not found: ", a, 'in', line[line_search_start:line_search_start+search_len], "--", repr(ex), ''.join(map(str,map(int, mask[line_search_start:line_search_start+182]))), file=misalignment_log)
        num_misalignments += 1
        search_len += len(a[1]) + EXTENSION_MARGIN_ON_ALIGN_FAILURE
  field_spans.sort()
  print (num_misalignments, "misalignments","occurred")
  misalignment_log.close()


def sort_splits(lst:list, delim_crit, key):
    i = 0
    while i < len(lst):
      j = i = i + 1
      while j < len(lst) and not delim_crit(lst[j]):
          j += 1
      lst[i:j] = sorted(lst[i:j], key=key)
      i = j

  
def span_class_vec(encoded, text, *, source, reference, num_classes) -> list[tuple]:
    offs = encoded['offset_mapping'][1:-1]
    span_start = offs[0][0]
    span_end = offs[-1][1]
    vecs = [(1,) + (0.,)*(num_classes - 1),]*len(encoded['offset_mapping'])
    clss = [{}]*len(encoded['offset_mapping'])
    if reference not in field_span_cache:
        read_field_spans(text, reference)
    field_span_idx = 0
    field_span = field_span_cache[reference]
    pos = max(span_start - SPAN_START_MARGIN, 0)
    end_pos = span_end
    eli_start = 0
    while field_span_idx < len(field_span) and field_span[field_span_idx][1] <= pos:
      field_span_idx += 1  
    while field_span_idx < len(field_span) and field_span[field_span_idx][0] < end_pos:
        while eli_start < len(offs) and offs[eli_start][1] <= field_span[field_span_idx][0] - SPAN_START_MARGIN:
            eli_start += 1
        if eli_start >= len(offs):
              break
        text_idx = field_span[field_span_idx][0]
        eli = eli_start
        #skip tokens in front of span
        while eli < len(offs) and offs[eli][1] <= field_span[field_span_idx][0]:
            eli += 1
        el=offs[eli]
        if  offs[eli][0] < field_span[field_span_idx][1] and el[0] != text_idx and not (text[el[0]] == ' ' and el[0] + 1 == text_idx):
                print("Unaligned:",  '('+ str(field_span[field_span_idx][3]) + ')', '(' + text[el[0]:el[1]] + ')')
        while eli < len(offs) and offs[eli][0] < field_span[field_span_idx][1]:
            el=offs[eli]
            field_type_idx = field_span[field_span_idx][2]
            vecs[eli + 1] = (0.,) + vecs[eli + 1][1 : field_type_idx]  + (1.,) +  vecs[eli + 1][field_type_idx+1:]
            clss[eli + 1] = {'idx': field_type_idx, 'mdf': encode_mdf.field_spec_splited[field_type_idx], 'text': text[el[0]:el[1]]}
            eli += 1

        field_span_idx += 1

    return vecs
