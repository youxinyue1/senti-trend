package com.sentitrend.entity;

import java.time.LocalDateTime;

/**
 * 实体类：采集任务（对应 crawl_task 表，表4-9）
 */
public class CrawlTask {

    public enum Status { PENDING, RUNNING, SUCCESS, FAILED }

    private String taskId;
    private Long sourceId;
    private String keyword;
    private Status status;
    private LocalDateTime planTime;
    private Integer fetchCount;
    private Integer retryCount;
    private String errorMsg;

    public String getTaskId() { return taskId; }
    public void setTaskId(String taskId) { this.taskId = taskId; }
    public Long getSourceId() { return sourceId; }
    public void setSourceId(Long sourceId) { this.sourceId = sourceId; }
    public String getKeyword() { return keyword; }
    public void setKeyword(String keyword) { this.keyword = keyword; }
    public Status getStatus() { return status; }
    public void setStatus(Status status) { this.status = status; }
    public LocalDateTime getPlanTime() { return planTime; }
    public void setPlanTime(LocalDateTime planTime) { this.planTime = planTime; }
    public Integer getFetchCount() { return fetchCount; }
    public void setFetchCount(Integer fetchCount) { this.fetchCount = fetchCount; }
    public Integer getRetryCount() { return retryCount; }
    public void setRetryCount(Integer retryCount) { this.retryCount = retryCount; }
    public String getErrorMsg() { return errorMsg; }
    public void setErrorMsg(String errorMsg) { this.errorMsg = errorMsg; }
}
