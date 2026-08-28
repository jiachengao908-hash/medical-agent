import decImg from '../../assets/home_banner_dec.png'
import portraitImg from '../../assets/home_banner_portrait.png'
import { APP_NAME, APP_SUBTITLE } from '@/configs'
import styles from './index.module.scss'

export default function HomeBanner() {
  return (
    <div className={styles.banner}>
      <div className={styles.content}>
        <h1 className={styles.title}>{APP_NAME}</h1>
        <p className={styles.subtitle}>{APP_SUBTITLE}</p>
      </div>
      <div className={styles.decoration}>
        <img src={portraitImg} alt={APP_NAME} className={styles.portrait} />
        <img src={decImg} alt="装饰背景" className={styles.decImage} />
      </div>
    </div>
  )
}
