"""Exercise the actual hybrid selector on crossings without downloading data."""
from unittest import TestCase
from challenge import generate, REGIMES, REPEATS, pooled
from hybrid_eval import trial, START, FRESH
from recall_eval import frozen, read
from team_guard import EXTRA, trial as guarded_trial
from missing_kits import START as KIT_START, trial as kit_trial
from shirt_overlap import measure as shirt_links, translations
from shirt_scale import trial as scale_trial


class HybridBenchTests(TestCase):
    def test_small_player_translation_keeps_opponents_apart(self):
        for missing in (False,True):
            with self.subTest(missing=missing):
                row = translations(10,missing)
                self.assertEqual((row['tp'],row['fp'],row['fn']),(8,0,0))

    def test_single_pixel_box_shift_must_not_confirm_a_blocker(self):
        # Hold the actual image fixed and shift just the reported box.
        row = shirt_links([19],missing=False,shifts=(-1,1))
        self.assertEqual((row['fp'],row['wrong_verified']),(0,0))
        self.assertEqual((row['tp'],row['fn']),(4,0))

    def test_two_pixel_box_shift_preserves_narrow_shirt_links(self):
        for missing in (False,True):
            with self.subTest(missing=missing):
                row = shirt_links((18,19),missing,(-2,2))
                self.assertEqual((row['fp'],row['wrong_verified']),(0,0))
                self.assertEqual((row['tp'],row['fn']),(8,0))

    def test_three_pixel_shift_with_contrasting_collar_and_shorts(self):
        for missing in (False,True):
            with self.subTest(missing=missing):
                row = shirt_links((18,19),missing,(-3,3),band=True)
                self.assertEqual((row['tp'],row['fp'],row['fn'],row['wrong_verified']),(8,0,0,0))

    def test_pixel_overlap_with_a_missing_source_vector(self):
        # Nineteen of twenty shirt columns covered, mirrored on both sides.
        row = shirt_links([19],missing=True)
        self.assertEqual((row['tp'],row['fp'],row['fn']),(2,0,0))
        # Without any visible shirt, one motion guess is still wrong.
        row = shirt_links([20],missing=False)
        self.assertEqual((row['tp'],row['fp'],row['wrong_verified']),(1,1,0))

    def test_rebuild_team_hints_with_absent_null_empty_and_zero_shirts(self):
        self.assertGreaterEqual(KIT_START,EXTRA+REPEATS)
        row = kit_trial('crossing',KIT_START)['guard']
        self.assertGreater(row['labels'],0)
        self.assertGreater(row['tp'],0)
        self.assertLessEqual(row['tp'],10)

    def test_shirt_scale_preserves_votes_and_links(self):
        for votes_only in (False,True):
            rows = scale_trial('crossing',KIT_START,votes_only=votes_only)
            self.assertGreater(rows['original']['labels'],0)
            for name in ('quarter','mixed','tiny'):
                self.assertEqual(rows[name],rows['original'])

    def test_team_guard_crossings_and_missing_team_control(self):
        rows = [guarded_trial((regime,start)) for start in (START,EXTRA) for regime in REGIMES]
        for row in rows:
            for key in ('full','no_team'):
                self.assertEqual(row[key]['hybrid'],row[key]['guard'])
            for key in ('partial','no_vectors'):
                self.assertEqual(row[key]['hybrid']['tp'],row[key]['guard']['tp'])
                self.assertGreaterEqual(row[key]['hybrid']['fp'],row[key]['guard']['fp'])
        for key in ('partial','no_vectors'):
            methods = pooled([row[key] for row in rows])['methods']
            self.assertLess(methods['guard']['fp'],methods['hybrid']['fp'])

    def test_crossing_smoke_with_and_without_shirt_samples(self):
        full,partial = [],[]
        for regime in REGIMES:
            report,truth = generate(regime,START)
            a,b,n,total = trial((regime,START,report,truth))
            self.assertTrue(0<n<total)
            full.append(a)
            partial.append(b)
        for group in (full,partial):
            methods = pooled(group)['methods']
            self.assertGreater(methods['hybrid']['tp'],methods['recall']['tp'])
            self.assertLess(methods['hybrid']['fp'],methods['recall']['fp'])
        self.assertGreater(pooled(partial)['methods']['hybrid']['tp'],
                           pooled(partial)['methods']['verified']['tp'])

    def test_frozen_corpora_and_counts(self):
        data = read('hybrid_eval')
        for k,v in frozen().items():
            self.assertEqual(data[k],v)
        original = read('recall_crossing')
        self.assertEqual(data['original']['corpus_sha256'],original['corpus_sha256'])
        for k,v in data['original']['methods']['recall'].items():
            self.assertEqual(v,original['total']['methods']['recall'][k])
        fresh = data['fresh_full']
        self.assertEqual(fresh['corpus_sha256'],FRESH)
        self.assertGreater(fresh['first_index'],read('verification')['last_index'])
        self.assertEqual(fresh['last_index'],START+REPEATS-1)
        partial = data['fresh_partial']
        self.assertEqual((partial['masked_tracks'],partial['tracks']),(1326,2640))
        self.assertEqual(fresh['methods']['recall'],partial['methods']['recall'])
        for group in (data['original'],fresh,partial):
            self.assertEqual((group['clips'],group['positives']),(120,1200))
            for row in group['methods'].values():
                self.assertEqual(row['tp']+row['fn'],group['positives'])
                self.assertEqual(row['tp']+row['fp'],row['count'])
                self.assertEqual(row['precision'],row['tp']/row['count'])
                self.assertEqual(row['recall'],row['tp']/group['positives'])
            self.assertGreater(group['methods']['hybrid']['f1'],group['methods']['recall']['f1'])

    def test_sportsmot_motion_only_counts(self):
        replay = read('hybrid_eval')['sportsmot']
        self.assertEqual((replay['clips'],replay['positives'],replay['changed_links']),(15,740,0))
        for mode in ('hybrid','recall'):
            self.assertEqual(replay['methods'][mode],read('recall_val')['total']['selected'])
