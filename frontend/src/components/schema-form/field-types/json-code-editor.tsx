import { useColorModeContext } from "@/contexts";
import { json } from "@codemirror/lang-json";
import { oneDark } from "@codemirror/theme-one-dark";
import CodeMirror from "@uiw/react-codemirror";

type Props = {
    value: string;
    onChange: (value: string) => void;
    onBlur?: () => void;
};

/** CodeMirror JSON editor (lazy chunk; only for nested JSON values). */
const JsonCodeEditor = ({ value, onChange, onBlur }: Props) => {
    const { mode } = useColorModeContext();
    return (
        <div onBlur={onBlur}>
            <CodeMirror
                value={value}
                height="auto"
                maxHeight="240px"
                extensions={[json()]}
                theme={mode === "dark" ? oneDark : "light"}
                basicSetup={{ lineNumbers: true, foldGutter: true }}
                onChange={onChange}
            />
        </div>
    );
};

export default JsonCodeEditor;
