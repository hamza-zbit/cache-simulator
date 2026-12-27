#!/usr/bin/env python3
"""
Configurable Cache Simulator
Supports Direct-mapped, Fully Associative, N-way Set-Associative
Replacement: LRU, FIFO, RANDOM
"""

import math
import random
from collections import OrderedDict, deque
from typing import List, Tuple, Dict, Any


class CacheLine:
    def __init__(self):
        self.valid = False
        self.tag = None


class CacheSimulator:
    def __init__(
        self,
        capacity: int,
        block_size: int,
        associativity: int,
        replacement: str = "LRU",
        address_bits: int = 32,
    ):
        if capacity <= 0 or block_size <= 0:
            raise ValueError("Capacity and block size must be positive")
        if capacity % block_size != 0:
            raise ValueError("Capacity must be a multiple of block size")
        if associativity < 1:
            raise ValueError("Associativity must be >= 1")
        if capacity // block_size < associativity:
            raise ValueError("Not enough blocks for the requested associativity")

        self.capacity = capacity
        self.block_size = block_size
        self.associativity = associativity
        self.replacement = replacement.upper()
        self.address_bits = address_bits

        self.num_blocks = capacity // block_size
        self.num_sets = self.num_blocks // associativity

        self.offset_bits = int(math.log2(block_size))
        self.index_bits = int(math.log2(self.num_sets)) if self.num_sets > 1 else 0
        self.tag_bits = address_bits - self.offset_bits - self.index_bits

        self.sets: List[List[CacheLine]] = [
            [CacheLine() for _ in range(associativity)] for _ in range(self.num_sets)
        ]

        if self.replacement == "LRU":
            self.lru: List[OrderedDict] = [OrderedDict() for _ in range(self.num_sets)]
        elif self.replacement == "FIFO":
            self.fifo: List[deque] = [deque() for _ in range(self.num_sets)]

        self.hits = 0
        self.misses = 0
        self.accesses = 0
        # Per-instance seeded RNG so RANDOM replacement is reproducible
        self.rng = random.Random(42)

    def _get_fields(self, address: int) -> Tuple[int, int, int]:
        offset = address & ((1 << self.offset_bits) - 1)
        index = (
            (address >> self.offset_bits) & ((1 << self.index_bits) - 1)
            if self.index_bits > 0
            else 0
        )
        tag = address >> (self.offset_bits + self.index_bits)
        return tag, index, offset

    def access(self, address: int) -> bool:
        self.accesses += 1
        tag, index, _ = self._get_fields(address)
        cache_set = self.sets[index]

        for way, line in enumerate(cache_set):
            if line.valid and line.tag == tag:
                self.hits += 1
                self._update_on_hit(index, way)
                return True

        self.misses += 1
        victim = self._select_victim(index)
        cache_set[victim].valid = True
        cache_set[victim].tag = tag
        self._update_on_miss(index, victim)
        return False

    def _update_on_hit(self, index: int, way: int):
        if self.replacement == "LRU":
            if way in self.lru[index]:
                self.lru[index].move_to_end(way)
            else:
                self.lru[index][way] = None

    def _update_on_miss(self, index: int, way: int):
        if self.replacement == "LRU":
            self.lru[index][way] = None
            self.lru[index].move_to_end(way)
            while len(self.lru[index]) > self.associativity:
                self.lru[index].popitem(last=False)
        elif self.replacement == "FIFO":
            if way not in self.fifo[index]:
                self.fifo[index].append(way)

    def _select_victim(self, index: int) -> int:
        cache_set = self.sets[index]
        for way, line in enumerate(cache_set):
            if not line.valid:
                if self.replacement == "FIFO":
                    self.fifo[index].append(way)
                return way

        if self.replacement == "LRU":
            if self.lru[index]:
                victim = next(iter(self.lru[index]))
                del self.lru[index][victim]
                return victim
            return 0
        elif self.replacement == "FIFO":
            if self.fifo[index]:
                return self.fifo[index].popleft()
            return 0
        else:  # RANDOM
            return self.rng.randrange(self.associativity)

    def reset_stats(self):
        self.hits = 0
        self.misses = 0
        self.accesses = 0

    def get_stats(self) -> Dict[str, Any]:
        hit_rate = self.hits / self.accesses if self.accesses else 0.0
        miss_rate = self.misses / self.accesses if self.accesses else 0.0
        return {
            "accesses": self.accesses,
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate": round(hit_rate, 6),
            "miss_rate": round(miss_rate, 6),
            "capacity": self.capacity,
            "block_size": self.block_size,
            "associativity": self.associativity,
            "replacement": self.replacement,
            "num_sets": self.num_sets,
            "offset_bits": self.offset_bits,
            "index_bits": self.index_bits,
            "tag_bits": self.tag_bits,
        }

    def __str__(self):
        s = self.get_stats()
        return (
            f"Cache({s['capacity']}B, blk={s['block_size']}B, "
            f"{s['associativity']}-way, {s['replacement']}) "
            f"hits={s['hits']} misses={s['misses']} "
            f"hit_rate={s['hit_rate']:.4f}"
        )


def run_trace(cache: CacheSimulator, addresses: List[int], reset: bool = True) -> Dict[str, Any]:
    if reset:
        cache.reset_stats()
    for addr in addresses:
        cache.access(addr)
    return cache.get_stats()
