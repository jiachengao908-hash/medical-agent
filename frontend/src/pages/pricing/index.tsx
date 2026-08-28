import styles from './index.module.scss'

export default function Pricing() {
  return (
    <main className={styles.container}>
      <section className={styles.card}>
        <span className={styles.badge}>OPEN SOURCE</span>
        <h1>开源版本，无需订阅</h1>
        <p>
          Medical Agent 的核心代码以 Apache-2.0 许可证开放。运行模型与网络搜索产生的费用由你配置的服务提供商收取。
        </p>
        <div className={styles.actions}>
          <a
            className={styles.primary}
            href="https://github.com/jiachengao908-hash/medical-agent"
            target="_blank"
            rel="noreferrer"
          >
            查看 GitHub 仓库
          </a>
          <a className={styles.secondary} href="/">
            返回问诊首页
          </a>
        </div>
      </section>
    </main>
  )
}
