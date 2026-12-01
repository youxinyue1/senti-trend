package com.sentitrend.control;

import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class DeduplicatorTest {

    @Test
    void simhashIsStableForSameTokens() {
        Deduplicator deduplicator = new Deduplicator(mock(JdbcTemplate.class));
        long a = deduplicator.simhash(List.of("食堂", "涨价", "学生", "不满"));
        long b = deduplicator.simhash(List.of("食堂", "涨价", "学生", "不满"));
        assertEquals(a, b);
        // 词频加权投票与顺序无关
        long reordered = deduplicator.simhash(List.of("不满", "学生", "涨价", "食堂"));
        assertEquals(a, reordered);
    }

    @Test
    void simhashDiffersForDifferentContent() {
        Deduplicator deduplicator = new Deduplicator(mock(JdbcTemplate.class));
        long a = deduplicator.simhash(List.of("食堂", "涨价", "学生", "不满"));
        long b = deduplicator.simhash(List.of("校运会", "开幕", "天气", "晴朗"));
        assertFalse(a == b);
    }

    @Test
    void isDuplicateUsesHammingThreshold() {
        JdbcTemplate jdbc = mock(JdbcTemplate.class);
        long base = 0b1010_1010L;
        when(jdbc.queryForList(anyString(), eq(Long.class))).thenReturn(List.of(base));
        Deduplicator deduplicator = new Deduplicator(jdbc);

        // 汉明距离 1，判为重复
        assertTrue(deduplicator.isDuplicate(base ^ 0b1L));
        // 汉明距离 4，超过阈值 3，不判重
        assertFalse(deduplicator.isDuplicate(base ^ 0b1111L));
    }
}
