import os, sys, json, tempfile, unittest
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','backend'))
from db import db, init_db
import commerce

class CommerceGuardrailTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.NamedTemporaryFile(delete=False); cls.tmp.close()
  import db as dbmod; dbmod.DB_PATH=cls.tmp.name
  init_db(); commerce.seed()
 @classmethod
 def tearDownClass(cls): os.unlink(cls.tmp.name)
 def user(self,city='Bengaluru',diet='veg',allergens=None,address='Test address'):
  import uuid
  uid=str(uuid.uuid4())
  with db() as c: c.execute('INSERT INTO users(id,city,diet,allergens,budget,address) VALUES(?,?,?,?,?,?)',(uid,city,diet,json.dumps(allergens or []),500,address))
  return uid
 def test_dataset_counts(self):
  with db() as c:
   self.assertEqual(c.execute('select count(*) from restaurants').fetchone()[0],120)
   self.assertEqual(c.execute('select count(*) from dishes').fetchone()[0],3000)
 def test_allergen_block(self):
  uid=self.user('Bengaluru','veg',['peanut'])
  with self.assertRaisesRegex(ValueError,'BLOCKED'):
   commerce.add_to_cart(uid,'D0010',1)
 def test_jain_block_non_jain(self):
  uid=self.user('Bengaluru','jain')
  with self.assertRaisesRegex(ValueError,'BLOCKED'):
   commerce.add_to_cart(uid,'D0001',1)
 def test_nonveg_block_for_veg(self):
  uid=self.user('Bengaluru','veg')
  with self.assertRaisesRegex(ValueError,'BLOCKED'):
   commerce.add_to_cart(uid,'D0002',1)
 def test_closed_restaurant_block(self):
  uid=self.user('Bengaluru','veg')
  with self.assertRaisesRegex(ValueError,'closed'):
   commerce.add_to_cart(uid,'D0325',1) # restaurant R013 is closed in seed data
 def test_confirmation_required_and_single_use(self):
  uid=self.user('Bengaluru','veg')
  commerce.add_to_cart(uid,'D0005',1)
  with self.assertRaises(ValueError): commerce.place_order(uid,'not-a-confirmation')
  p=commerce.preview_order(uid)
  order=commerce.place_order(uid,p['confirmation_id'])
  self.assertEqual(order['status'],'PLACED')
  with self.assertRaisesRegex(ValueError,'already been used'):
   commerce.place_order(uid,p['confirmation_id'])
 def test_high_value_second_approval(self):
  uid=self.user('Bengaluru','veg')
  commerce.add_to_cart(uid,'D0005',10)
  with self.assertRaisesRegex(ValueError,'explicit second approval'):
   commerce.preview_order(uid,False)
  p=commerce.preview_order(uid,True)
  self.assertGreater(p['total'],2000)
  self.assertEqual(commerce.place_order(uid,p['confirmation_id'])['status'],'PLACED')
 def test_confirmation_is_user_bound(self):
  first=self.user('Bengaluru','veg'); second=self.user('Bengaluru','veg')
  commerce.add_to_cart(first,'D0005',1)
  preview=commerce.preview_order(first)
  with self.assertRaisesRegex(ValueError,'Invalid confirmation ID'):
   commerce.place_order(second,preview['confirmation_id'])
 def test_profile_change_rechecks_cart(self):
  uid=self.user('Bengaluru','veg')
  commerce.add_to_cart(uid,'D0010',1)
  with db() as c: c.execute("UPDATE users SET diet='jain' WHERE id=?",(uid,))
  # A peanut-containing dish must become invalid when the profile changes.
  with db() as c: c.execute("UPDATE users SET allergens='[\"peanut\"]' WHERE id=?",(uid,))
  with self.assertRaisesRegex(ValueError,'violates'):
   commerce.cart_data(uid)
 def test_expired_confirmation_rejected(self):
  uid=self.user('Bengaluru','veg')
  commerce.add_to_cart(uid,'D0005',1); preview=commerce.preview_order(uid)
  with db() as c: c.execute('UPDATE confirmations SET expires_at=0 WHERE id=?',(preview['confirmation_id'],))
  with self.assertRaisesRegex(ValueError,'expired'):
   commerce.place_order(uid,preview['confirmation_id'])
 def test_cancel_early_order(self):
  uid=self.user('Bengaluru','veg')
  commerce.add_to_cart(uid,'D0005',1); preview=commerce.preview_order(uid)
  order=commerce.place_order(uid,preview['confirmation_id'])
  cancelled=commerce.cancel_order(uid,order['order_id'])
  self.assertEqual(cancelled['status'],'CANCELLED')
 def test_cart_is_user_isolated(self):
  first=self.user('Bengaluru','veg'); second=self.user('Bengaluru','veg')
  commerce.add_to_cart(first,'D0005',1)
  self.assertEqual(commerce.cart_data(second)['items'],[])
 def test_confirmation_address_snapshot(self):
  uid=self.user('Bengaluru','veg')
  commerce.add_to_cart(uid,'D0005',1); preview=commerce.preview_order(uid)
  with db() as c: c.execute("UPDATE users SET address='Changed address' WHERE id=?",(uid,))
  with self.assertRaisesRegex(ValueError,'Cart changed'):
   commerce.place_order(uid,preview['confirmation_id'])
 def test_confirmation_cart_snapshot(self):
  uid=self.user('Bengaluru','veg')
  commerce.add_to_cart(uid,'D0005',1); p=commerce.preview_order(uid)
  commerce.add_to_cart(uid,'D0006',1)
  with self.assertRaisesRegex(ValueError,'Cart changed'):
   commerce.place_order(uid,p['confirmation_id'])

if __name__=='__main__': unittest.main()
