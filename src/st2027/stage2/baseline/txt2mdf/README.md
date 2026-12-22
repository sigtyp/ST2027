BSD-2-Clause License

Copyright (c) 2026 Andrei Shcherbakov andreas@softwareengineer.pro


A supervised machine learning model which converts a dictionary text (optionally, with markup) into MDF format (see, for instance, https://software.sil.org/shoebox/mdf/ for the description of MDF). Makes use of a pre-trained *BERT and cross-attention between dictionary text and relevant rules, plus extra dense neural layers.

Note that the mode is intrincically a span classification one, rather than a true sequence generator, so it is not capable of alter dictionary text before placing it into MDF fields. It does allows a rather fuzzy alignment between a training text and the respective "golden" MDF, adjusting for occasional mismatches, including rare long gaps (for example, dictionary page headings). However, in predicted output MDF files, every record will be exactly taken from a respective spas of the original dictionary text. An exception is \sn field, where a sence number may be auto generated or converted from Roman to Arabic numerals.

Rules should be prepared in JSON format. Prompting an LLM with the structure requirements (described below) and a dictionary preamble may be the easiest way to produce rules for particular dictionaries, still a manual review is recommended.

The top level JSON dictionary should at least contain a "rules":rule_list entry. For example,

{
   "rules": [
      "Read the left column completely before the right column",
      "Rejoin words broken solely by line wrapping, for example Gross-vater, verallge-meinert and Ver-lorenes."
   ]
}

A common rule file effective for all supplied dictionaries, should be provided. If no common rules are available, supply an empty rule list by placing the following into the JSOM file:

{ "rules": [] }


Use mdf_tagger module:

  python3 -m mdf_tagger arguments ...

to train or test model and to predict (produce) MDF files for existing dictionary texts. Run it without arguments to see the usage info.

A "typical" example of model training command:

  python3 -m mdf_tagger \
    --dict hebrew-german-10pages.txt burushaski-french.txt udmurt-finnish.txt
    --gold hebrew-german-10pages.mdf burushaski-french.mdf udmurt-finnish.mdf \
    --per-dictionary-rules hebrew-german_parsing_mdf_guide.json burushaski-french_parsing_mdf_guide.json udmurt-finnish_parsing_mdf_guide.json \
    --epochs  180 \
    --rules common_parsing_mdf_guide.json \
    --save my_model_name_e180.model \
    train

A test run example (replace 'test' with 'predict' to generate predicted spans and MDF files):

  python3 -m mdf_tagger \
    --dict thai-russian.txt hebrew-german.txt nahuatl-spanish.txt \
    --gold thai-russian.mdf hebrew-german.mdf nahuatl-spanish.mdf \
    --rules common_parsing_mdf_guide.json \
    --per-dictionary-rules thai-russian_parsing_mdf_guide.json hebrew-german_parsing_mdf_guide.json nahuatl-spanish_parsing_mdf_guide.json \
    --load my_model_name_e180.model \
    test

 
The script:
  
  python split_dict.py mdf_file dictionary_text_file rule_file 

may be used in order to split a dictionary into a training and a test partitions without breaking dictionary articles.
The script also can substitute abbreviations, marking each one with an <abbr> tag. Abbreviations are looked up in the "abbreviations" entry (a sibling to "rules" one) within the top level dictionary of a rules file provided, as in the following example:

{
    "rules": [ ... ],
    "abbreviations": {
        "mass.": "massoretisch",
        "c.": "Status constructus",
        "St. c.": "Status constructus"
    }
}


Welcome to address any issues or proposals regarding the model to Andrei (Andreas) Shcherbakov [ andreas@softwareengineer.pro ].

This software was developed as an organiser's baseline contribution to the Shared Task on Collaborative Dictionary Digitization [ https://sigtyp.github.io/st2027-dicts.html ] to be held in year 2027 by the ACL Special Interest Group on Typology (SIGTYP) [ https://sigtyp.github.io/ ].