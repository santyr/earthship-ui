import copy,unittest
from household.codec import loads,canonical,identity
from household.weather_blob_storage import encode,decode

class StorageTests(unittest.TestCase):
    def original(self,issue):
        return dict(weather_id=issue,evidence_id=issue,native_forecast={'source_original':{'forecast':issue}},
                    production={'model_originals':{'model':{'weights':[1,2,3]}},
                                'source_originals':{'source':{'forecast':issue}},
                                'admissions':{'model':{'approved':True}},'rows':[issue]})

    def test_exact_reconstruction_and_cross_issue_deduplication(self):
        a,ab=encode(self.original('a'));b,bb=encode(self.original('b'))
        self.assertEqual(decode(loads(a),ab.__getitem__),self.original('a'))
        self.assertEqual(decode(loads(b),bb.__getitem__),self.original('b'))
        self.assertEqual(len(set(ab)&set(bb)),2)
        self.assertEqual(len(set(ab)|set(bb)),4)

    def test_missing_or_corrupt_original_never_reconstructs(self):
        raw,blobs=encode(self.original('a'));capsule=loads(raw)
        with self.assertRaises(KeyError):decode(capsule,{}.__getitem__)
        pin=next(iter(blobs));bad=dict(blobs);body=loads(bad[pin]);body['uncompressed_bytes']+=1;bad[pin]=canonical(body)
        with self.assertRaises(ValueError):decode(capsule,bad.__getitem__)

    def test_duplicate_and_arbitrary_paths_refused_even_with_resealed_capsule(self):
        raw,blobs=encode(self.original('a'))
        for path in (['production','rows','0'],None):
            capsule=loads(raw)
            if path is None:capsule['references'].append(copy.deepcopy(capsule['references'][0]))
            else:capsule['references'][0]['path']=path
            capsule['capsule_id']=identity({k:v for k,v in capsule.items() if k!='capsule_id'})
            with self.assertRaises(ValueError):decode(capsule,blobs.__getitem__)

    def test_original_hash_prevents_residual_mutation(self):
        raw,blobs=encode(self.original('a'));capsule=loads(raw);capsule['original_bytes_sha256']='0'*64
        capsule['capsule_id']=identity({k:v for k,v in capsule.items() if k!='capsule_id'})
        with self.assertRaises(ValueError):decode(capsule,blobs.__getitem__)

if __name__=='__main__':unittest.main()
