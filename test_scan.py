import unittest
from unittest.mock import patch
import scan

class Filters(unittest.TestCase):
    def test_issue(self):
        item=dict(title="Bounty $40",html_url="https://github.com/example/project/issues/2",state="open",author_association="OWNER")
        self.assertTrue(scan.usable(item))
        for field,value in [("state","closed"),("author_association","NONE"),("body","no AI"),("assignees",["dev"]),("html_url","https://example.org")]:
            self.assertFalse(scan.usable({**item,field:value}))

    def test_funding(self):
        for label, count in [("Deposit unconfirmed",0),("Funded",1),("No deposit",0)]:
            page='href="/open-jobs/'+'a'*36+'">Example</a></h3>45 USDC '+label+' View Details'
            with patch("scan.fetch",return_value=page):
                self.assertEqual(len(scan.molt()[1]),count)

    def test_privacy(self):
        for fee,logs,count in [(1,False,0),(0,True,0),(0,False,1)]:
            calls=[{"campaigns":[{"epoch_slug":"test"}]},
                   dict(title="Test",acceptingSubmissions=True,deadline="2099-01-01T00:00:00Z",entryFeeUsd=fee),
                   {"deliverables":[dict(name="bundle",required=logs)]}]
            with patch("scan.fetch",side_effect=calls):
                self.assertEqual(len(scan.desk()[1]),count)
