from search_util import allowance
import re

def index_with_sub (needle, haystack, haystack_start, repl_set, max_len, gap_allowance, start_mask):
  s = haystack_start #haystack cursor
  allo = allowance.Allowance(gap_allowance)
  haystack_stop = min(len(haystack), haystack_start + max_len)
  best_match = None
  while s < haystack_stop:
      if start_mask and not start_mask[s]:
        s += 1
        continue
      #ensure match start isn't in the midst of word or number
      if s > 0 and haystack[s].isalpha() and haystack[s-1].isalpha() \
                or haystack[s].isdigit() and haystack[s-1].isdigit():
        s += 1
        continue
      
      allo.reset()
      p = m_p = s #haystack cursor (after/before a gap)
      g = m_g = 0 #needle cursor   (after/before a gap)
      #Allowed omission count for haystack and needle, respactively
      pdr = 0 #we want to know an exact start position in haystack
      gdr = len(needle) // 12 #a simplistic hueristic :(
      dist = 0 #Manhattan edit distance for a gap

      while g < len(needle) and p < len(haystack):

          prev_p, prev_g = p, g
          if start_mask and not start_mask[p]:
            break

          #try exact match
          if needle[g] == haystack[p]:
              allo.use(p - m_p)
              g += 1
              p += 1
              pdr = allo.avail()
              m_p, m_g, dist = p,g,0 #fix match
          else:
            #try regexp-to-substring match
            for sub in repl_set:
              m = sub[0].match(haystack, p)
             # print (sub, p, m, g, needle[g:g+len(sub[1])])
              if (m and (sub[1] or g) and sub[1] == needle[g:g+len(sub[1])]):
                  g += len(sub[1])
                  allo.use(p - m_p)
                  p = m.span()[1]
                  pdr = allo.avail()
                  m_p, m_g, dist = p,g,0 #fix match
                  break
            else:
              #no match here -- try various edits to recover
              if gdr > m_g - g < dist and p > m_p:
                #trade p for g, keeping same Manhatten distance
                p -= 1
                g += 1
              else:
                #explore greater Manhattan distance
                dist += 1
                #p moves forward as far as possible
                p = min(m_p + min(dist, pdr), haystack_stop)
                #g takes the rest to fit the distance chosen
                g = m_g + dist - (p - m_p)
                if g - m_g > gdr:
                     #out of the remaining needle's omission quota
                     #so match attempt starting at s is unsuccessful
                     break
                #print("D","crd", dist, g, p)
                #adjust remaining omission quotas
                gdr -= (g-prev_g)
                pdr -= (p-prev_p)

      if g >= len(needle):
         if best_match:
           bs,bp  = best_match[0:2]
           if bp - bs > m_p - s:
            best_match = (s, m_p, m_g)
         else:
               best_match = (s, m_p, m_g)
               if allo.sum_used() < 3:
                  #blitz match!
                  return best_match
      s += 1
  if not best_match:
        raise ValueError("Not found by index_with_sub")
  return best_match
  
     








haystack = "Th!s is a t3s-\nt str1ng."
needle = "test"
substitutions = [(r"!", "i"), (r"3", "e"), (r"1", "i"),   (r'-\n\s*', '')]
comp_substitutions = [(re.compile(r[0]), r[1]) for r in substitutions]
"""
try:
    print(index_with_sub(needle, haystack, 0, comp_substitutions))
except:
    print ("Nfound.")
"""



                  
              
