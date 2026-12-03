import { Link } from "react-router-dom";
import { useGetCoursesQuery } from "../services/courseApi";
import CourseGrid from "../shared/CourseGrid";
import {
  ArrowRightIcon,
  ChatIcon,
  PlayIcon,
  UploadIcon,
  LayersIcon,
  SparkIcon,
  TimelineIcon
} from "../shared/icons";
import { btnPrimary, btnSecondary, SectionHeading } from "../shared/ui";

/** 三步流程：与真实产品链路一一对应，不写空泛宣传语 */
const STEPS = [
  {
    icon: UploadIcon,
    title: "上传课程视频",
    description: "把你手上的课程视频接入平台，支持常见格式，上传后自动排队解析。"
  },
  {
    icon: LayersIcon,
    title: "解析成知识点",
    description: "结合语音转写与画面文字，把整段视频切成带时间戳的知识节点。"
  },
  {
    icon: ChatIcon,
    title: "边看边问",
    description: "播放到任何节点，AI 助手都知道你在看哪里，答案会标注对应时间点。"
  }
];

/** 能力点：每条都能在页面上找到对应入口，避免「空泛区块」 */
const CAPABILITIES = [
  {
    icon: TimelineIcon,
    title: "节点时间轴",
    description: "视频按知识点分段展示，点一下直接跳到该段开头。"
  },
  {
    icon: ChatIcon,
    title: "进度对齐问答",
    description: "提问不需要复述上下文，助手按你当前的播放位置作答。"
  },
  {
    icon: SparkIcon,
    title: "学习笔记沉淀",
    description: "对话与节点总结可一键存为笔记，并锚定到视频时间点。"
  }
];

const HomePage = () => {
  const { data: courses, isLoading } = useGetCoursesQuery();
  const featuredCourses = courses?.slice(0, 3) ?? [];
  const totalCourses = courses?.length ?? 0;

  return (
    <div className="space-y-16 sm:space-y-20">
      {/* ---------------------------------------------------------- 价值主张 */}
      <section className="rounded-2xl border border-border bg-card px-6 py-12 sm:px-10 sm:py-16">
        <div className="mx-auto max-w-3xl text-center">
          <span className="inline-flex items-center gap-2 rounded-full border border-border bg-muted px-3 py-1 text-xs font-medium text-muted-foreground">
            <SparkIcon className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
            AI 辅助学习
          </span>

          {/* 价值主张：一句话说清「输入什么、得到什么」 */}
          <h1 className="mt-5 text-3xl font-semibold leading-tight text-foreground sm:text-4xl lg:text-5xl">
            把课程视频，变成可检索、可提问的知识点
          </h1>
          <p className="mx-auto mt-5 max-w-2xl text-base leading-relaxed text-muted-foreground">
            视频知识点解析 + 智能问答。学习时不用拖着进度条来回找，
            知识点自动分段，提问会结合你正在看的内容回答。
          </p>

          <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
            <Link to="/courses" className={btnPrimary}>
              浏览课程
              <ArrowRightIcon className="h-4 w-4" aria-hidden="true" />
            </Link>
            <Link to="/assistant" className={btnSecondary}>
              <ChatIcon className="h-4 w-4" aria-hidden="true" />
              试用 AI 助手
            </Link>
          </div>

          {totalCourses > 0 && (
            <p className="mt-6 text-sm text-muted-foreground">
              已有 <span className="font-semibold text-foreground">{totalCourses}</span> 门课程完成知识点解析
            </p>
          )}
        </div>
      </section>

      {/* ---------------------------------------------------------- 三步流程 */}
      <section aria-labelledby="home-steps-heading">
        <SectionHeading
          id="home-steps-heading"
          eyebrow="工作流程"
          title="三步开始学习"
          description="从上传到提问，每一步都有明确的产出物。"
        />

        <ol className="mt-8 grid gap-5 md:grid-cols-3">
          {STEPS.map((step, index) => {
            const Icon = step.icon;
            return (
              <li
                key={step.title}
                className="relative rounded-xl border border-border bg-card p-6 transition-[border-color,box-shadow] duration-base ease-out hover:border-secondary/40 hover:shadow-soft"
              >
                <div className="flex items-center gap-3">
                  <span
                    className="flex h-10 w-10 items-center justify-center rounded-lg bg-accent-soft text-accent"
                    aria-hidden="true"
                  >
                    <Icon className="h-5 w-5" />
                  </span>
                  <span
                    className="text-xs font-semibold uppercase tracking-wide text-muted-foreground"
                    aria-hidden="true"
                  >
                    第 {index + 1} 步
                  </span>
                </div>
                <h3 className="mt-4 text-base font-semibold text-foreground">{step.title}</h3>
                <p className="mt-1.5 text-sm leading-relaxed text-muted-foreground">
                  {step.description}
                </p>
              </li>
            );
          })}
        </ol>
      </section>

      {/* ---------------------------------------------------------- 能力点 */}
      <section aria-labelledby="home-capabilities-heading">
        <SectionHeading
          id="home-capabilities-heading"
          eyebrow="学习流程预览"
          title="学习过程中能得到什么"
          description="下面这些能力都已在播放页可用。"
        />

        <div className="mt-8 grid gap-5 sm:grid-cols-3">
          {CAPABILITIES.map((item) => {
            const Icon = item.icon;
            return (
              <div key={item.title} className="rounded-xl border border-border bg-card p-5">
                <Icon className="h-5 w-5 text-accent" aria-hidden="true" />
                <h3 className="mt-3 text-sm font-semibold text-foreground">{item.title}</h3>
                <p className="mt-1.5 text-sm leading-relaxed text-muted-foreground">
                  {item.description}
                </p>
              </div>
            );
          })}
        </div>

        <div className="mt-5 flex items-center gap-2 rounded-xl border border-border bg-muted/60 px-4 py-3 text-sm text-muted-foreground">
          <PlayIcon className="h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
          <span>播放页左侧是视频，中间是节点时间轴，右侧是 AI 助手 —— 三者联动。</span>
        </div>
      </section>

      {/* ---------------------------------------------------------- 课程预览 */}
      <section aria-labelledby="home-courses-heading">
        <SectionHeading
          id="home-courses-heading"
          eyebrow="课程预览"
          title="精选课程"
          description="先看看课程结构，再决定从哪门开始。"
          action={
            <Link
              to="/courses"
              className="inline-flex min-h-[36px] items-center gap-1.5 rounded-lg px-2 text-sm font-medium text-accent transition-colors duration-fast ease-out hover:text-accent-hover"
            >
              查看全部
              <ArrowRightIcon className="h-4 w-4" aria-hidden="true" />
            </Link>
          }
        />
        <div className="mt-6">
          <CourseGrid
            courses={featuredCourses}
            isLoading={isLoading}
            skeletonCount={3}
          />
        </div>
      </section>
    </div>
  );
};

export default HomePage;
