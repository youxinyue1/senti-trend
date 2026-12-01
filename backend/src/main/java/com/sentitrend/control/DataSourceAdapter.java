package com.sentitrend.control;

import java.time.LocalDateTime;
import java.util.List;

/**
 * 控制类（接口）：数据源适配器（对应类清单 DataSourceAdapter）
 * FileAdapter 与 MockAdapter 均实现该接口，对上层 SchedulerService 透明。
 *
 * @param keyword 采集关键词，可空（空表示不按关键词过滤）
 * @param since   游标位置，只返回 publishTime 晚于该时刻的数据；null 表示全量
 */
public interface DataSourceAdapter {

    List<RawPost> fetch(String keyword, LocalDateTime since) throws Exception;
}
