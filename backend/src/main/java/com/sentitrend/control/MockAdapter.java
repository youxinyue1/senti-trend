package com.sentitrend.control;

import org.springframework.stereotype.Component;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;

/**
 * 控制类：模拟数据适配器（对应类清单 MockAdapter）
 * 数据源不可用时降级使用，每次按当前时间生成带随机后缀的帖子，
 * 保证断网环境下采集链路仍可演示（报告容错性需求）。
 */
@Component
public class MockAdapter implements DataSourceAdapter {

    private static final String[] PLATFORMS = {"weibo", "zhihu", "tieba"};
    private static final String[] TEMPLATES = {
            "学校食堂又涨价了，一顿饭快吃不起了",
            "考研确认系统太卡了，照片传了好几次",
            "校运会开幕式挺精彩的，方阵很整齐",
            "图书馆预约抢不到座位，八点就秒光",
            "宿舍校园网又断了，报修没人处理",
            "今天食堂的新菜品还不错，价格也可以",
            "考研倒计时，图书馆全是人",
            "运动会彩排吵得宿舍没法休息"
    };

    @Override
    public List<RawPost> fetch(String keyword, LocalDateTime since) {
        ThreadLocalRandom rnd = ThreadLocalRandom.current();
        int count = rnd.nextInt(5, 12);
        List<RawPost> result = new ArrayList<>();
        LocalDateTime now = LocalDateTime.now();
        for (int i = 0; i < count; i++) {
            String content = TEMPLATES[rnd.nextInt(TEMPLATES.length)];
            if (keyword != null && !keyword.isBlank() && !content.contains(keyword)) continue;
            LocalDateTime publishTime = now.minusMinutes(rnd.nextInt(1, 120));
            if (since != null && !publishTime.isAfter(since)) continue;
            String postId = "mock-" + System.currentTimeMillis() + "-" + i;
            result.add(new RawPost(postId, PLATFORMS[rnd.nextInt(PLATFORMS.length)],
                    content, publishTime, rnd.nextInt(0, 500)));
        }
        return result;
    }
}
