import mdf_process.encode_mdf as encode_mdf
from functools import reduce
import mdf_process.seek_mdf as seek_mdf
import  sys
import random
import  os
import findall
import json
#An utility to split a plain dictionary text into a train and a test parts
#while preserving entry boundaries
#Usage: python3 split_dict <mdf file> <text file> <rules JSON file>
#The resulting text goes to the standard output.
ADD_MARKUP = False

weights = (.8, .2)
mdf_file = sys.argv[2]
dict_file = sys.argv[1]
rule_file = sys.argv[3]
splits = sys.argv[4:6]

with open(rule_file) as rulf:
    rules = json.load(rulf)
    abbrs = rules['abbreviations']

def dict_edit(text, *, head_word_span):
    if ADD_MARKUP:
        text = ( text[:head_word_span[0]] +
        #boldize headword
        "<b>" + text[head_word_span[0]:head_word_span[1]] + "</b>"
        + text[head_word_span[1]:])
    return findall.subst_all(text, None, abbrs)

def mdf_edit(text):
    return findall.subst_all(text, None, abbrs)

def split_dict_with_mdf(text_file, mdf_file):
    with open(text_file) as txf:
        text = txf.read()
    seek_mdf.read_field_spans(text, mdf_file)
    spans = seek_mdf.field_span_cache[mdf_file]
    lx_index = encode_mdf.field_idx_dict['\\lx']
    lx_only = list(filter(lambda rec: rec[1][2] == lx_index, enumerate(spans)))
    #each article starts with \ls
    print (spans[0:6])
    articles = reduce(lambda grps, el: grps + [[el]] if el[2] == lx_index else grps[:-1]+[grps[-1] + [el]], spans, [])

    artspans = [(min(rec[0] for rec in articles[i]),
                min(rec[0] for rec in articles[i+1])
                    if i < len(articles) - 1 else
                max(rec[1] for rec in articles[i]))
                for i in range(len(articles))]
                
    bin = [(open(os.path.join(splt, os.path.basename(dict_file)), 'w'),
            open(os.path.join(splt, os.path.basename(mdf_file)), 'w'))
           for splt in splits]


    for b,_ in bin:
        #write preample
        b.write(text[:spans[0][0]])
    for mdfrecs, ls in zip(articles, artspans):
        b,m = random.choices(bin, weights=weights, k=1) [0]
        b.write(dict_edit(text[ls[0]:ls[1]], head_word_span=(mdfrecs[0][0]-ls[0], mdfrecs[0][1]-ls[0])))
        m.write(''.join(mdf_edit(' '.join(mdrec[3])) + '\n' for mdrec in mdfrecs))
    for b,m in bin:
        #write postamble
        b.write(text[spans[-1][1]:])
        b.close()
        m.close()

    
split_dict_with_mdf(dict_file, mdf_file)
