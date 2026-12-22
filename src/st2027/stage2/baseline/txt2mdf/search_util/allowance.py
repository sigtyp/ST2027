import unittest
from dataclasses import dataclass

class Allowance:
    @dataclass
    class Elem:
       val : int
       min_count : int
       match_step : int
       max_count : int

       def quota(self,matches):
         return min(self.min_count + matches // self.match_step, self.max_count)
      
    def reset(self):
        self.match_count = 0
        self.allowances_used  = [0] * len(self.allowances)

    def __init__(self, init):
        self.allowances = list(map(lambda args : self.Elem(*args), init))
        self.reset()
 
    def sum_used(self):
        return sum(a.val * u for a,u in zip(self.allowances, self.allowances_used))
                
    def use(self, val):
        if val > 0:
          for i, e  in enumerate(self.allowances):
            if val <= e.val:
                self.allowances_used[i] += 1
                break
        self.match_count += 1

    def avail(self):
        for i in range(len(self.allowances) - 1, -1, -1):
            if self.allowances[i].quota(self.match_count) > self.allowances_used[i]:
                return self.allowances[i].val
                #return avail
        return 0

    #self.allowance_used = [0] * len(allowances)



#unit test
TEST_SEQUENCES=(
   (0, 1, 2, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 34, 2, 2, 1),
   (2, 2, 1, 1, 1, 1, 1, 2, 2, 2, 2, 64,64,64,64,64,64,64,64,64, 2, 1, 1, 1)
)

TEST_ALLOW_INIT_0 = ((1, 1, 3, 5), (2, 1, 4, 3), (64, 0, 12, 1))

class TestAllowanceMethods(unittest.TestCase):

    def run_usage_sequence(self, allowances_init, seq):
        allow = Allowance(allowances_init)
        return tuple(allow.avail() for _ in map(allow.use, seq))
 	
    def test_seq(self):
        print ("GGGGGY!...", zip(*TEST_SEQUENCES),"MMM")
        i, o = TEST_SEQUENCES
        self.assertEqual(self.run_usage_sequence(TEST_ALLOW_INIT_0, i), o)


if __name__ == '__main__':
    unittest.main()
