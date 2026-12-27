
local translations = {
    en = {
        demonstration = "DEMONSTRATION",
        technique = "TECHNIQUE",
        exercise = "EXERCISE",
        continued = "continued"
    },
    fr = {
        demonstration = "DÉMONSTRATION",
        technique = "TECHNIQUE",
        exercise = "EXERCICE",
        continued = "suite"
    }
}

local labels = translations.en

local function latex(text)
    return pandoc.RawBlock("latex", text)
end

local function latex_title(inlines)
    local doc = pandoc.Pandoc({
        pandoc.Plain(inlines)
    })

    return pandoc.write(doc, "latex"):gsub("%s+$", "")
end

function Meta(meta)
    local lang = pandoc.utils.stringify(meta.lang or "en")
    labels = translations[lang] or translations.en
end

function Div(el)
    if el.classes:includes("table-of-contents") then
        return {
            latex("\\clearpage"),
            latex("\\tableofcontents")
        }
    end

    local label

    if el.classes:includes("demonstration") then
        label = labels.demonstration

    elseif el.classes:includes("included") then
        if el.classes:includes("techniques") then
            label = labels.technique
        elseif el.classes:includes("exercises") then
            label = labels.exercise
        end
    end

    if not label then
        return nil
    end

    local name = ""

    for _, block in ipairs(el.content) do
        if block.t == "Header" then
            name = latex_title(block.content)
            break
        end
    end

    local blocks = pandoc.List()

    blocks:insert(latex(
        "\\begin{technologybox}{" ..
        label .. "}{" .. name .. "}{" ..
        labels.continued .. "}"
    ))

    local previous = nil

    for _, block in ipairs(el.content) do
        if previous == "Para" and block.t == "Para" then
            blocks:insert(latex("\\vspace{6pt}"))
        end

        blocks:insert(block)
        previous = block.t
    end

    blocks:insert(latex("\\end{technologybox}"))

    return blocks
end

function Header(el)
    if el.level == 1 then
        local name = latex_title(el.content)

        return latex(
            "\\begin{center}\n" ..
            "{\\LARGE\\bfseries " .. name .. "\\par}\n" ..
            "\\end{center}"
        )
    end

    if el.level == 2 then
        return {
            latex("\\clearpage"),
            el
        }
    end
end

return {
    { Meta = Meta },
    { Div = Div },
    { Header = Header }
}
