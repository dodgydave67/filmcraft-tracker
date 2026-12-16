import re
import unittest
from unittest.mock import patch
import sync


class Checks(unittest.TestCase):
    def setUp(self):
        self.rows = {'D01':sync.register()['D01']}
        self.item = {'number':6568,'body':'- [ ] **D01 · Release changes** — A check'}

    def test_tick_untick_and_format(self):
        for box,done in [('x',True),('X',True),(' ',False)]:
            self.item['body'] = '   * ['+box+'] **D01 · Release changes**'
            self.assertEqual(sync.parse(self.rows,[self.item])[0]['D01'][1],done)

    def test_renamed_moved(self):
        self.item.update(number=6578,body='- [x] D01 New title')
        found,notes = sync.parse(self.rows,[self.item])
        self.assertEqual(found['D01'][:2],(6578,True))
        self.assertEqual(len(notes),3)

    def test_source_and_description_changes(self):
        row = self.rows['D01']
        text = self.item['body'] + ' ' + row['Proposed check'] + ' ' + row['Adobe starting point']
        self.assertEqual(sync.parse(self.rows,[dict(self.item, body=text)])[1],[])
        for field in ('Adobe starting point','Proposed check'):
            changed = dict(self.item,body=text.replace(row[field],'changed'))
            self.assertEqual(len(sync.parse(self.rows,[changed])[1]),1)

    def test_deployed_table_matches_register(self):
        page = (sync.ROOT/'index.html').read_text(encoding='utf-8')
        ids = re.findall(r'<tr data-branch=.*?<td><b>([DF]\d+)</b>', page)
        self.assertCountEqual(ids, list(sync.register()))
        self.assertEqual(page.count('class="state"'),len(ids))

    def test_reject_incomplete_and_ambiguous(self):
        line = self.item['body']
        for text in ('',line+'\n'+line,line+'\n- [ ] D99 new','<!-- '+line+' -->','~~~\n'+line+'\n~~~'):
            with self.assertRaises(ValueError):
                sync.parse(self.rows,[dict(self.item,body=text)])

    def test_status(self):
        for state,draft,result in [('OPEN',True,'In progress'),('OPEN',False,'In review'),
                                  ('CLOSED',False,'Outstanding'),('MERGED',False,'Awaiting verification')]:
            pr = dict(state=state,isDraft=draft)
            self.assertEqual(sync.status(False,'',[pr]),result)
            self.assertEqual(sync.status(True,'',[pr]),'Completed')
        self.assertEqual(sync.status(False,'[in progress]',[]),'In progress')
        self.assertEqual(sync.direct_links('PR #23 and '+sync.REPO+'/pull/48'),{23,48})

    def test_parent_or_context_cannot_sign_off(self):
        r = self.rows['D01']
        r['Related work'] = sync.REPO+'/pull/23'
        pr = dict(number=23,url=r['Related work'],state='MERGED',title='A change')
        issue = dict(self.item,title='Renamed',state='CLOSED',updatedAt='2026-01-01T00:00:00Z',
                     timelineItems={'nodes':[{'source':pr}]})
        with patch('sync.query',return_value={'i6568':issue}):
            result = sync.snapshot(self.rows)['checks']['D01']
            self.assertEqual(result['related'],[23])
            self.assertEqual(result['status'],'Outstanding')
            pr['title']='D01 Release changes'
            self.assertEqual(sync.snapshot(self.rows)['checks']['D01']['status'],'Awaiting verification')
            issue['body']=issue['body'].replace('[ ]','[x]')
            self.assertEqual(sync.snapshot(self.rows)['checks']['D01']['status'],'Completed')


if __name__ == '__main__':
    unittest.main()

