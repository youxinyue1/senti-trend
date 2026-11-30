-- senti-trend 数据库初始化脚本
-- 对应报告表4-8至表4-15，共八张表
-- 说明：PostgreSQL 无 TINYINT/DATETIME，enabled 用 SMALLINT，时间用 TIMESTAMP；
-- 自增主键用 GENERATED ALWAYS AS IDENTITY；rank 为保留字，加引号使用。

CREATE TABLE IF NOT EXISTS data_source (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        VARCHAR(64)  NOT NULL,
    type        VARCHAR(16)  NOT NULL CHECK (type IN ('FILE','MOCK','API')),
    endpoint    VARCHAR(512),
    rate_limit  INT          NOT NULL DEFAULT 100,
    enabled     SMALLINT     NOT NULL DEFAULT 1,
    create_time TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS crawl_task (
    task_id     VARCHAR(32)  PRIMARY KEY,
    source_id   BIGINT       NOT NULL REFERENCES data_source(id),
    keyword     VARCHAR(64),
    status      VARCHAR(16)  NOT NULL DEFAULT 'PENDING'
                CHECK (status IN ('PENDING','RUNNING','SUCCESS','FAILED')),
    plan_time   TIMESTAMP    NOT NULL DEFAULT NOW(),
    fetch_count INT          NOT NULL DEFAULT 0,
    retry_count INT          NOT NULL DEFAULT 0,
    error_msg   VARCHAR(255)
);

CREATE TABLE IF NOT EXISTS topic (
    topic_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        VARCHAR(128) NOT NULL,
    heat        DOUBLE PRECISION NOT NULL DEFAULT 0,
    pos_ratio   DOUBLE PRECISION,
    neg_ratio   DOUBLE PRECISION,
    post_count  INT          NOT NULL DEFAULT 0,
    first_seen  TIMESTAMP,
    last_seen   TIMESTAMP,
    status      VARCHAR(16)  NOT NULL DEFAULT 'ACTIVE'
                CHECK (status IN ('ACTIVE','ARCHIVED'))
);

CREATE TABLE IF NOT EXISTS post (
    post_id      VARCHAR(64) PRIMARY KEY,
    topic_id     BIGINT REFERENCES topic(topic_id),
    platform     VARCHAR(16) NOT NULL,
    content      TEXT        NOT NULL,
    publish_time TIMESTAMP   NOT NULL,
    like_count   INT         NOT NULL DEFAULT 0,
    simhash      BIGINT,
    created_at   TIMESTAMP   NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_post_publish_time ON post(publish_time);
CREATE INDEX IF NOT EXISTS idx_post_simhash ON post(simhash);
CREATE INDEX IF NOT EXISTS idx_post_topic ON post(topic_id);

CREATE TABLE IF NOT EXISTS keyword (
    id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    topic_id BIGINT      NOT NULL REFERENCES topic(topic_id),
    word     VARCHAR(64) NOT NULL,
    weight   DOUBLE PRECISION NOT NULL,
    "rank"   INT         NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_keyword_topic ON keyword(topic_id);

CREATE TABLE IF NOT EXISTS sentiment_result (
    result_id  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    post_id    VARCHAR(64) NOT NULL UNIQUE REFERENCES post(post_id),
    label      VARCHAR(8)  NOT NULL CHECK (label IN ('POS','NEU','NEG')),
    score      DOUBLE PRECISION NOT NULL CHECK (score BETWEEN -1 AND 1),
    confidence VARCHAR(8)  NOT NULL CHECK (confidence IN ('HIGH','LOW')),
    method     VARCHAR(8)  NOT NULL CHECK (method IN ('RULE','LLM')),
    reason     VARCHAR(255),
    created_at TIMESTAMP   NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS alert_rule (
    rule_id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    topic_id            BIGINT NOT NULL REFERENCES topic(topic_id),
    heat_threshold      DOUBLE PRECISION NOT NULL,
    neg_ratio_threshold DOUBLE PRECISION,
    duration_minutes    INT NOT NULL DEFAULT 30,
    channel             VARCHAR(32) NOT NULL DEFAULT 'DASHBOARD',
    enabled             SMALLINT    NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS alert_record (
    record_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    rule_id      BIGINT NOT NULL REFERENCES alert_rule(rule_id),
    trigger_time TIMESTAMP NOT NULL DEFAULT NOW(),
    heat_value   DOUBLE PRECISION NOT NULL,
    neg_ratio    DOUBLE PRECISION,
    status       VARCHAR(16) NOT NULL DEFAULT 'UNREAD'
                 CHECK (status IN ('UNREAD','READ','HANDLED'))
);

-- ============ 种子数据（演示模式用，正式采集数据由 F1 链路写入） ============

INSERT INTO data_source (name, type, endpoint, rate_limit) VALUES
    ('演示CSV数据源', 'FILE', '/data/seed_posts.csv', 100),
    ('模拟适配器',    'MOCK', NULL, 100);

INSERT INTO topic (name, heat, pos_ratio, neg_ratio, post_count, first_seen, last_seen) VALUES
    ('高校食堂涨价 学生 物价',      86.4, 0.12, 0.71, 42, NOW() - INTERVAL '20 hours', NOW() - INTERVAL '1 hour'),
    ('考研报名 确认 时间',          72.1, 0.35, 0.28, 35, NOW() - INTERVAL '30 hours', NOW() - INTERVAL '2 hours'),
    ('校运会 开幕式 天气',          45.7, 0.60, 0.10, 21, NOW() - INTERVAL '12 hours', NOW() - INTERVAL '30 minutes'),
    ('图书馆 座位 预约系统',        38.2, 0.18, 0.55, 17, NOW() - INTERVAL '50 hours', NOW() - INTERVAL '3 hours'),
    ('校园网 故障 报修',            25.9, 0.08, 0.80, 12, NOW() - INTERVAL '8 hours',  NOW() - INTERVAL '20 minutes');

INSERT INTO keyword (topic_id, word, weight, "rank") VALUES
    (1, '食堂', 0.82, 1), (1, '涨价', 0.77, 2), (1, '物价', 0.51, 3),
    (2, '考研', 0.88, 1), (2, '报名', 0.74, 2), (2, '确认', 0.49, 3),
    (3, '校运会', 0.85, 1), (3, '开幕式', 0.66, 2), (3, '天气', 0.42, 3),
    (4, '图书馆', 0.80, 1), (4, '座位', 0.71, 2), (4, '预约', 0.55, 3),
    (5, '校园网', 0.83, 1), (5, '故障', 0.70, 2), (5, '报修', 0.44, 3);

-- 演示帖子：每个话题若干条，platform 覆盖三种来源
INSERT INTO post (post_id, topic_id, platform, content, publish_time, like_count, simhash) VALUES
    ('p0001', 1, 'weibo',  '食堂又涨价了，一荤一素快二十块，学生吃不起了', NOW() - INTERVAL '2 hours', 156, 8112983746123456789),
    ('p0002', 1, 'zhihu',  '如何看待高校食堂连续调价？物价上涨成本转嫁给学生合理吗', NOW() - INTERVAL '3 hours', 89, 8112983746123456712),
    ('p0003', 1, 'weibo',  '食堂涨价但分量还少了，真的离谱', NOW() - INTERVAL '5 hours', 67, 8112983746123456733),
    ('p0004', 1, 'tieba',  '学校食堂价格公示一下很难吗，涨得不明不白', NOW() - INTERVAL '6 hours', 45, 8112983746123456801),
    ('p0005', 2, 'weibo',  '考研报名确认时间出来了，大家别错过网上确认', NOW() - INTERVAL '4 hours', 203, 7222983746123456801),
    ('p0006', 2, 'zhihu',  '考研网上确认需要哪些材料？一篇讲清楚流程', NOW() - INTERVAL '7 hours', 178, 7222983746123456855),
    ('p0007', 2, 'weibo',  '确认系统又卡了，照片传了三次才成功', NOW() - INTERVAL '9 hours', 54, 7222983746123456890),
    ('p0008', 3, 'weibo',  '校运会开幕式好精彩，方阵表演太整齐了', NOW() - INTERVAL '1 hours', 320, 6333983746123456801),
    ('p0009', 3, 'tieba',  '明天校运会第二天，天气预报说有雨不知道会不会延期', NOW() - INTERVAL '2 hours', 76, 6333983746123456842),
    ('p0010', 4, 'zhihu',  '图书馆预约系统根本抢不到座位，早上八点秒光', NOW() - INTERVAL '5 hours', 132, 5444983746123456801),
    ('p0011', 4, 'weibo',  '图书馆座位预约规则能不能改改，占座不来的太多了', NOW() - INTERVAL '8 hours', 98, 5444983746123456833),
    ('p0012', 5, 'weibo',  '校园网又崩了，晚上高峰期根本用不了，报修没人管', NOW() - INTERVAL '1 hours', 210, 4555983746123456801),
    ('p0013', 5, 'tieba',  '宿舍区网络故障第三天了，运营商和学校互相推', NOW() - INTERVAL '3 hours', 87, 4555983746123456820);

INSERT INTO sentiment_result (post_id, label, score, confidence, method, reason) VALUES
    ('p0001', 'NEG', -0.72, 'HIGH', 'RULE', NULL),
    ('p0002', 'NEG', -0.35, 'LOW',  'LLM',  '质疑调价合理性，负面倾向但措辞克制'),
    ('p0003', 'NEG', -0.81, 'HIGH', 'RULE', NULL),
    ('p0004', 'NEG', -0.55, 'HIGH', 'RULE', NULL),
    ('p0005', 'NEU',  0.05, 'HIGH', 'RULE', NULL),
    ('p0006', 'POS',  0.42, 'LOW',  'LLM',  '提供帮助信息，情绪偏正面'),
    ('p0007', 'NEG', -0.48, 'HIGH', 'RULE', NULL),
    ('p0008', 'POS',  0.86, 'HIGH', 'RULE', NULL),
    ('p0009', 'NEU',  0.10, 'LOW',  'LLM',  '陈述天气担忧，无明显极性'),
    ('p0010', 'NEG', -0.63, 'HIGH', 'RULE', NULL),
    ('p0011', 'NEG', -0.50, 'HIGH', 'RULE', NULL),
    ('p0012', 'NEG', -0.78, 'HIGH', 'RULE', NULL),
    ('p0013', 'NEG', -0.66, 'HIGH', 'RULE', NULL);

INSERT INTO alert_rule (topic_id, heat_threshold, neg_ratio_threshold, duration_minutes) VALUES
    (1, 80.0, 0.6, 30),
    (5, 20.0, 0.7, 15);

INSERT INTO alert_record (rule_id, trigger_time, heat_value, neg_ratio, status) VALUES
    (1, NOW() - INTERVAL '1 hour', 86.4, 0.71, 'UNREAD'),
    (2, NOW() - INTERVAL '10 minutes', 25.9, 0.80, 'UNREAD');

-- 同一规则在未处置前只允许一条 UNREAD 记录。
-- 应用层已用 INSERT … WHERE NOT EXISTS 判重，但并发事务仍可能同时通过检查；
-- 该部分唯一索引是最终兜底，多实例部署时仍保证不产生重复未读记录。
CREATE UNIQUE INDEX IF NOT EXISTS uk_alert_record_unread
    ON alert_record(rule_id) WHERE status = 'UNREAD';
