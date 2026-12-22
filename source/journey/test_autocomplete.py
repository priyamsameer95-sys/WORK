"""Exercise the actual client functions without contacting any providers."""
import subprocess
import unittest
from pathlib import Path


class AutocompleteTests(unittest.TestCase):
    def test_history_and_filters(self):
        script = (Path(__file__).parent.parent / 'app/web/input.js').read_text()
        history = script[script.index('const searchIdeas'):script.index('let selected')]
        filters = script[script.index('function filterShortcuts'):script.index('function showSuggestions')]
        program = """
const assert = require('node:assert/strict');
const document = {querySelectorAll:()=>[{dataset:{query:'air quality in India'}}]};
const normalize = s => s.toLowerCase();
let value = null;
const localStorage = {getItem:()=>value, setItem:(_,v)=>{value=v}};
""" + history + filters + """
for (const q of ['weather','rainfall','air quality in India','Weather','https://weather','API key 1234','test@example.org'])
  rememberTopic(q);
assert.deepEqual(recentTopics(), ['weather','air quality in India','rainfall']);
value = 'invalid';
assert.deepEqual(recentTopics(), []);
value = '["https://example.com","<unsafe>","weather",null]';
assert.deepEqual(recentTopics(), ['weather']);
localStorage.getItem=localStorage.setItem=()=>{ throw new Error('Blocked'); };
rememberTopic('weather');
assert.deepEqual(recentTopics(), []);
const scope = {};
const facets = {values:{type:['JSON','CSV'],access:['No API key','Open access']}};
const group = {live:2, totals:{type:[3,0], access:[1,1]}};
const labels = (kind,rules=[])=>filterShortcuts(group,rules,kind).map(x=>x.label);
assert.deepEqual(labels('s'),['No key','Testable','JSON']);
assert.deepEqual(labels('d'),['Open access','JSON']);
scope.try = true;
assert.deepEqual(labels('s',['No key']),['JSON']);
"""
        subprocess.run(['node','-'],input=program,text=True,check=True,timeout=10)
